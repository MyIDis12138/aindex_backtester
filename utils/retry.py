import time


def with_retry(fn, retries=3, delay=0.5, exceptions=(Exception,)):
    last = None
    for i in range(retries):
        try:
            return fn()
        except exceptions as e:
            last = e
            if i < retries - 1:
                time.sleep(delay * (i + 1))
    if last:
        raise last
