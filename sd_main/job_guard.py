
import sys
import logging

logger = logging.getLogger(__name__)

_job_handle = None  # must stay referenced for the whole process lifetime


def kill_children_on_exit() -> bool:
    """
    Put the current process into a Job Object with KILL_ON_JOB_CLOSE.
    When this process dies for any reason (including Task Manager
    "End task"), Windows closes the handle and kills every process in the job.
    """
    global _job_handle
    if sys.platform != "win32":
        return False
    try:
        import win32job
        import win32api

        job = win32job.CreateJobObject(None, "")
        info = win32job.QueryInformationJobObject(
            job, win32job.JobObjectExtendedLimitInformation
        )
        info["BasicLimitInformation"]["LimitFlags"] |= (
            win32job.JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE
        )
        win32job.SetInformationJobObject(
            job, win32job.JobObjectExtendedLimitInformation, info
        )
        win32job.AssignProcessToJobObject(job, win32api.GetCurrentProcess())

        _job_handle = job
        logger.info("Job object created; children will be killed with parent")
        return True
    except Exception as e:
        logger.warning(f"Could not create job object: {e}")
        return False