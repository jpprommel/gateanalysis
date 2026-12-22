"""SESSION SETTINGS, part 3 (big-toe analysis only). Edit for every new session.
Mark positions (full-frame px, synced iPad video) on one flat-foot frame per inner-side set, read off a gridded image
and checked against the automatic blob detector (within 3 px for every mark it found). Order: ankle bone, navicular, big-toe joint, big toe."""
INIT = {
 'B1': (384,  [(755, 1224), (622, 1336), (495, 1363), (399, 1381)]),
 'B3': (2814, [(799, 1223), (671, 1337), (542, 1367), (442, 1387)]),
 'A3': (3813, [(611, 1219), (541, 1278), (474, 1292), (423, 1304)]),
 'C2': (1236, [(288, 1185), (393, 1296), (511, 1319), (589, 1336)]),
 'C5': (3030, [(346, 1194), (457, 1310), (579, 1331), (663, 1347)]),
}
NAMES = ['ankle', 'navicular', 'toe_joint', 'big_toe']
FOOT = {'B1': 'R', 'B3': 'R', 'A3': 'R', 'C2': 'L', 'C5': 'L'}
