"""Tests for the metadata keys the cluster init script installs from, with curl and the metadata server stubbed."""

from __future__ import annotations

import subprocess
from pathlib import Path

import pytest

SCRIPT = Path(__file__).parents[1] / 'src/orchestration/assets/install_dependencies_on_cluster.sh'

CURL_STUB = r"""#!/usr/bin/env bash
# a metadata server: $METADATA/<key> holds a value, $METADATA/<key>.status an HTTP status
# (000 for a refused connection), and any other key is not set
echo "$*" >> "$METADATA/curl.log"
out=''
args=("$@")
for ((i = 0; i < ${#args[@]}; i++)); do
    [[ "${args[$i]}" == -o ]] && out="${args[$((i + 1))]}"
done
key="${args[${#args[@]}-1]##*/}"
if [[ -f "$METADATA/$key" ]]; then
    cat "$METADATA/$key" > "$out"
    printf 200
elif [[ -f "$METADATA/$key.status" ]]; then
    status=$(cat "$METADATA/$key.status")
    printf '%s' "$status"
    [[ "$status" == 000 ]] && exit 7
    exit 0
else
    printf 404
fi
"""


def resolve(tmp_path: Path, keys: dict[str, str]) -> subprocess.CompletedProcess[str]:
    """Source the script and resolve the package from the metadata `keys`.

    A key ending in `.status` sets the HTTP status of the key. `get_metadata_value`
    reads the same keys, and fails on a key that is not set.
    """
    metadata = tmp_path / 'metadata'
    metadata.mkdir()
    for key, value in keys.items():
        (metadata / key).write_text(value)
    bin_dir = tmp_path / 'bin'
    bin_dir.mkdir()
    (bin_dir / 'curl').write_text(CURL_STUB)
    (bin_dir / 'curl').chmod(0o755)
    script = f"""
        source '{SCRIPT}'
        get_metadata_value() {{ cat "$METADATA/${{1#attributes/}}"; }}
        resolve_package
        echo "PACKAGE_REF=$PACKAGE_REF PACKAGE_MEMBER=$PACKAGE_MEMBER"
    """
    return subprocess.run(
        ['bash', '-c', script],
        capture_output=True,
        text=True,
        env={'PATH': f'{bin_dir}:/usr/bin:/bin', 'METADATA': str(metadata)},
    )


def test_a_pps_cluster_names_the_ref_and_the_member(tmp_path: Path) -> None:
    result = resolve(tmp_path, {'PACKAGE_REF': 'pps-smoke-spark%40v1.0.0', 'PACKAGE_MEMBER': 'pps-smoke-spark'})
    assert result.returncode == 0, result.stderr
    assert result.stdout.strip() == 'PACKAGE_REF=pps-smoke-spark%40v1.0.0 PACKAGE_MEMBER=pps-smoke-spark'


def test_a_pts_cluster_reads_pts_ref_as_before(tmp_path: Path) -> None:
    """Without PACKAGE_REF, PTS_REF is read with get_metadata_value, and there is no member."""
    result = resolve(tmp_path, {'PTS_REF': 'pts%40v26.12.0rc48'})
    assert result.returncode == 0, result.stderr
    assert result.stdout.strip() == 'PACKAGE_REF=pts%40v26.12.0rc48 PACKAGE_MEMBER='


@pytest.mark.parametrize('status', ['503', '000'])
def test_a_failed_metadata_read_ends_the_script(tmp_path: Path, status: str) -> None:
    """Only a 404 means a key is not set: a server error or a refused connection fails, naming the key."""
    result = resolve(tmp_path, {'PACKAGE_REF.status': status, 'PTS_REF': 'pts%40v26.12.0rc48'})
    assert result.returncode != 0
    assert 'PACKAGE_REF=' not in result.stdout
    assert f'reading metadata key PACKAGE_REF failed: HTTP status {status}' in result.stderr


def test_metadata_reads_retry_refused_connections(tmp_path: Path) -> None:
    resolve(tmp_path, {'PTS_REF': 'pts%40v26.12.0rc48'})
    calls = (tmp_path / 'metadata' / 'curl.log').read_text().splitlines()
    assert calls
    assert all('--retry-connrefused' in call for call in calls)
