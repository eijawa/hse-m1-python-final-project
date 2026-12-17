import datetime
from datetime import UTC
from functools import partial

nowutc = partial(datetime.datetime.now, UTC)
