"""SESSION SETTINGS, part 1. Edit for every new session. The values below are a worked example of a three-setup session.
Exercise segments on the synced timeline (seconds from the start of the synced clips, 30 fps).
Offsets come from walking/sync_audio.py."""
FOOT_CM = 27.5      # measure the foot with a ruler, heel to longest toe. Without it use 0.15 x height (about 10% uncertain).
FOCUS = 'R'         # side being examined; the other side is the reference in the overlay videos
TOE_DIR = {'A': -1, 'B': -1, 'C': 1}   # side camera: +1 toes point to image right, -1 to image left
NO_TILT = {'C5'}    # sets whose rear tracking failed the visual check; their heel tilt is never reported
OFFSET_IPHONE_MINUS_IPAD = {'A': 3.870, 'B': 10.850, 'C': 6.635}   # audio cross-correlation
SRC = {('A','iphone'):'IMG_0306.MOV',('A','ipad'):'IMG_0427.MOV',('B','iphone'):'IMG_0307.MOV',('B','ipad'):'IMG_0428.MOV',
       ('C','iphone'):'IMG_0308.MOV',('C','ipad'):'IMG_0429.MOV'}
VIEW = {('A','iphone'):'rear45',('A','ipad'):'rear',('B','iphone'):'rear',('B','ipad'):'side',('C','iphone'):'rear',('C','ipad'):'side'}
SEGS = {  # name: (session, t0, t1, kind)
 'A1': ('A', 4, 61, 'two'), 'A2': ('A', 63, 109, 'single'), 'A3': ('A', 116, 154, 'single'),
 'B1': ('B', 9, 49, 'single'), 'B2': ('B', 53, 77, 'single'), 'B3': ('B', 88, 115, 'single'), 'B4': ('B', 118, 141, 'single'),
 'C1': ('C', 1, 34, 'two'), 'C2': ('C', 35, 57, 'single'), 'C3': ('C', 60, 81, 'single'), 'C5': ('C', 96, 118, 'single'),
 'C6': ('C', 119, 144, 'single')}
MASK_CAMS = {'A': ['ipad'], 'B': ['iphone', 'ipad'], 'C': ['iphone', 'ipad']}
BAND = {('A','ipad'): 400, ('A','iphone'): 650, ('C','iphone'): 1300}   # height (px) of the lower-leg band to crop; default 850
EMPTY_T = {'A': 0.3, 'B': 1.0, 'C': 86.0}   # a moment when nobody is in view (both cameras)
