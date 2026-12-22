"""The Ion logo's colours, for what ion-repo prints itself.

ion-score's `ui` still holds stone and fire: its grays, and its green, orange and red for what is
well, to handle or failed. Titles and choices take the logo's colours, so an orange text always
says something is to be handled. To move into ion-score's `ui` (ion-repo#T-436).
"""

from ion_score import ui

# The head of the ion, and the middle of its trail: pixels of `banner.LOGO`. The violet reads as
# well on a light terminal as on a dark one (contrast about 4 on both); the cyan on a dark one.
CYAN = ui.Color("121;223;255", "117")
VIOLET = ui.Color("103;107;246", "63")

ACCENT = CYAN  # the text beside the logo
TITLE = VIOLET  # a section, the header of a table
CHOICE = VIOLET  # what to type to choose
