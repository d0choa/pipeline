from pps.core import task_packages


def test_pyspark_task_is_registered_through_the_entry_point():
    assert 'pps_spark.tasks' in task_packages()
