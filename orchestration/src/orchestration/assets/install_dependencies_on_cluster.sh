#!/usr/bin/env bash

set -euo pipefail

set -x



readonly REPO_URI="https://github.com/opentargets/pipeline"
readonly UV_VERSION="0.13.13"
readonly METADATA_URI="http://metadata.google.internal/computeMetadata/v1/instance/attributes"

function err() {
    echo "[$(date +'%Y-%m-%dT%H:%M:%S%z')]: $*" >&2
    exit 1
}

function run_with_retry() {
    local -r cmd=("$@")
    local delay=5
    for ((i = 0; i < 5; i++)); do
        if "${cmd[@]}"; then
            return 0
        fi
        sleep "${delay}"
        delay=$((delay * 2))
    done
    err "Failed to run command: ${cmd[*]}"
}

function get_metadata_value() {
    /usr/share/google/get_metadata_value "$@"
}

# Print the value of an optional metadata key, nothing when it is not set (404).
# Any other failure, after retries, ends the script.
function optional_metadata() {
    local -r key="$1"
    local body code
    body=$(mktemp)
    code=$(curl -s --retry 5 --retry-connrefused -o "${body}" -w '%{http_code}' \
        -H 'Metadata-Flavor: Google' "${METADATA_URI}/${key}") || true
    case "${code}" in
        200) cat "${body}" ;;
        404) ;;
        *) rm -f "${body}"; err "reading metadata key ${key} failed: HTTP status ${code:-none}" ;;
    esac
    rm -f "${body}"
}

# PACKAGE_REF is the git tag to install (url-encoded, e.g. pps-smoke-spark%40v1.0.0),
# PTS_REF its alias on the pts clusters, read as before when PACKAGE_REF is not set.
# PACKAGE_MEMBER, when set, is the uv workspace member of the tag's package folder to
# install (e.g. pps-smoke-spark).
function resolve_package() {
    PACKAGE_REF=$(optional_metadata PACKAGE_REF)
    if [[ -z "${PACKAGE_REF}" ]]; then
        PACKAGE_REF=$(get_metadata_value attributes/PTS_REF)
    fi
    readonly PACKAGE_REF
    PACKAGE_MEMBER=$(optional_metadata PACKAGE_MEMBER)
    readonly PACKAGE_MEMBER
}

# The interpreter PySpark jobs run under. Dataproc exports it as PYSPARK_PYTHON
# from /etc/profile.d/effective-python.sh, which works the same on the 2.x
# (conda) and 3.0 (Pixi) images, so nothing here depends on where the image
# keeps its Python environment.
# https://cloud.google.com/dataproc/docs/tutorials/python-configuration
function spark_python() {
    set +u
    # shellcheck disable=SC1091
    source /etc/profile.d/effective-python.sh
    set -u
    if [[ -z "${PYSPARK_PYTHON:-}" || ! -x "${PYSPARK_PYTHON}" ]]; then
        err "PYSPARK_PYTHON is not set to an executable by /etc/profile.d/effective-python.sh"
    fi
    echo "${PYSPARK_PYTHON}"
}


function main() {
    local cluster_name
    cluster_name=$(get_metadata_value attributes/dataproc-cluster-name)
    echo "export DATAPROC_CLUSTER_NAME=${cluster_name}" >> /etc/profile.d/custom_env_vars.sh

    resolve_package
    if [[ -z "${PACKAGE_REF}" ]]; then
        echo "ERROR: Must specify PACKAGE_REF (or PTS_REF) metadata key"
        exit 1
    fi
    local python
    python=$(spark_python)
    "${python}" --version

    # uv goes into the same environment, then installs into it explicitly with
    # --python, rather than into whichever interpreter is first on PATH.
    if ! "${python}" -m pip --version; then
        "${python}" -m ensurepip
    fi
    run_with_retry "${python}" -m pip install "uv==${UV_VERSION}"

    # Temporary: a GitHub HTTP/2 defect makes unauthenticated fetches fail on
    # some git builds -- the ref advertisement returns 200, the pack negotiation
    # 401. Covers the fetch below. Remove once GitHub resolves it.
    # https://github.com/orgs/community/discussions/206581
    git config --system http.version HTTP/1.1

    # the ref is url-encoded (pts%40v...) for the git+ URL it used to go in
    local ref package project src
    ref=$(printf '%b' "${PACKAGE_REF//%/\\x}")
    package="${ref%@*}"
    # the repo folder of the package: pts for pts@v..., pps for pps-smoke-spark@v...
    project="${package%%-*}"
    src=$(mktemp -d)
    git -C "${src}" init -q
    git -C "${src}" remote add origin "${REPO_URI}.git"
    if [[ -n "${PACKAGE_MEMBER}" ]]; then
        git -C "${src}" sparse-checkout set "${project}"
    else
        # pts depends on ../datamodels as a path dependency, so both are checked out
        git -C "${src}" sparse-checkout set "${project}" datamodels
    fi
    run_with_retry git -C "${src}" fetch -q --depth 1 --filter=blob:none origin "${ref}"
    # blob:none fetches file contents lazily, during checkout
    run_with_retry git -C "${src}" checkout -q FETCH_HEAD
    git -C "${src}" log -1 --format="${package} source: %H %s"

    if [[ -n "${PACKAGE_MEMBER}" ]]; then
        # the export lists the member and the workspace members it depends on as
        # folders of the checkout, so one install covers them. pyspark and py4j
        # come from the image's Spark
        "${python}" -m uv export --quiet --project "${src}/${project}" --package "${PACKAGE_MEMBER}" \
            --frozen --no-dev --no-editable \
            --format pylock.toml --no-emit-package pyspark --no-emit-package py4j \
            --output-file "${src}/pylock.toml"
        echo "Install package..."
        run_with_retry "${python}" -m uv pip install --python "${python}" --no-break-system-packages \
            --preview-features pylock -r "${src}/pylock.toml"
    else
        # pyspark and py4j come from the image's Spark
        "${python}" -m uv export --quiet --project "${src}/${project}" --frozen --no-dev --no-emit-project \
            --format pylock.toml --no-emit-package pyspark --no-emit-package py4j \
            --output-file "${src}/pylock.toml"

        "${python}" -m uv pip uninstall --python "${python}" "${project}" || true
        echo "Install package..."
        run_with_retry "${python}" -m uv pip install --python "${python}" --no-break-system-packages \
            --preview-features pylock -r "${src}/pylock.toml"
        run_with_retry "${python}" -m uv pip install --python "${python}" --no-break-system-packages \
            --no-deps "${src}/${project}"
    fi
    # report only: packages the image ships may declare pins the lock does not meet
    "${python}" -m uv pip check --python "${python}" || true
    "${python}" -c 'import pyspark; print("pyspark", pyspark.__version__, pyspark.__file__)'
}

# sourced by the tests, which call the functions themselves
if [[ "${BASH_SOURCE[0]}" == "$0" ]]; then
    main
fi
