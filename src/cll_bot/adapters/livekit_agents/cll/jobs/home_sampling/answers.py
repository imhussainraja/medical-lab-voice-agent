"""Values and form keys that more than one part of the home sampling booking uses."""

TEAM = "team"  # a time the team fixes on its call
NEW_ADDRESS = "new"  # in the address of a new address until its landmark is asked
NONE = {"", "none", "no", "nahi", "nahin", "kuch nahi"}  # no landmark, no remark
OPEN_ASKED = "open_asked"  # the patient's open bookings were looked at: none, or the caller wants a new one
# Tests named that match several (or need a yes), still to be chosen: the name said -> its options and the
# question. Two at once ("cbc and rbc"): the model asked about one and forgot the other (2026-12-10).
TESTS_OPEN = "tests_open"
# In a change opened from a new booking's open bookings: the new booking as it was, put back when the caller
# goes back to it (2026-12-11: they had asked for a new booking, and were asked about the open ones again)
FROM_NEW = "from_new"
