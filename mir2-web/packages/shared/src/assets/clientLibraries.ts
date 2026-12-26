// Libraries and maps that the client needs (M0 set + M1 + M2 additions).
// Map 0 uses btArea 0, 3, 5 -> objects, objects4, objects6 (check: npm run assets:scan-map).
// hair2 replaces hair (Shanda hair.wzl is an empty stub); weapon is converted for the weapon layer.
// M2: monster libraries for the map-0 spawns in scope (Mon<Appr div 10 + 1>, MShare.pas:824-840) and DnItems for
// items on the ground: mon1 (森林雪人 Appr 1), mon3 (cats 25/26, 稻草人 27), mon11 (半兽人 100), mon17 (鸡 160,
// 鹿 161, 蛤蟆 162), dnitems.
// M3: items (bag and belt icons, Data\Items.wil, Share.pas:66) and stateitem (equipment doll and jewel icons,
// Data\StateItem.wil). Both come from the default folder: the Legend of mirt copies decode the same pixels for
// every GeeM2 Looks (probe 2026-11-14: 686 items and 423 state looks, all equal; 0 errors).
// M4: magic and magic2 (spell effects, Data\Magic.wil and Magic2.wil, WMain.pas), magicon (skill icons,
// Data\MagIcon.wil), mon4 (变异骷髅 Appr 37) and mon18 (神兽 Appr 170) for the summons.
// M5: npc (town merchants and quest NPCs, Data\Npc.wil, RaceImg 50), objects2 (spawn-town indoor maps 0132, 0138,
// 0140, 0141), objects3 (0140 storage). Bichon indoor shops (0102-0106, 0108) use objects only.
// M6: effect (Sabuk door/walls Appr 900-903 and projectiles), mmap (minimaps), objects5/objects7 (Sabuk and
// dungeon maps), and remaining 1.76 monster libraries (mon2, mon5-mon10, mon16, mon23) across Bichon King palace
// (0122), Mon Chong & Sabuk castle/shops/secret (3, 0150..0156, D701), Oma/Mine/Wooma/Zuma dungeons.
// M8: mon12 (野猪, 蜘蛛 Appr 110-119), mon13 (钳虫 120-121), mon14 (蝎蛇 130), mon15 (触龙神 140).
// M10: objects8-10 (魔龙城 maps), mon21 (牛魔 Appr 200-207), mon22 (魔龙 Appr 210-218). These five come from the
// Korean client only; 24 others merge Shanda and Korean frames (packages/assets/src/korea.ts).
export const CLIENT_LIBRARIES = [
  'tiles', 'smtiles', 'objects', 'objects2', 'objects3', 'objects4', 'objects5', 'objects6', 'objects7',
  'hum', 'hair2', 'weapon',
  'mon1', 'mon2', 'mon3', 'mon4', 'mon5', 'mon6', 'mon7', 'mon8', 'mon9', 'mon10',
  'mon11', 'mon12', 'mon13', 'mon14', 'mon15', 'mon16', 'mon17', 'mon18', 'mon23', 'mon21', 'mon22',
  'objects8', 'objects9', 'objects10',
  'npc', 'effect', 'mmap', 'dnitems', 'items', 'stateitem',
  'prguse', 'prguse2', 'prguse3', 'chrsel', 'magic', 'magic2', 'magicon',
] as const;

// M8: every MapInfo map reached by gates from 比奇 (0), 沃玛森林 (1), 毒蛇山谷 (2) and 盟重 (3), plus their no-gate
// copies. GeeM2-only maps (dygw, hsdk*, ygfx*, fox*) are left out: they use objects8+ (not in the Shanda client).
// M9: 白日门 (11), 丛林迷宫 / 赤月峡谷 (12, plus the no-gate copy D10071) and 封魔谷 (4). 苍月岛 (5) and 魔龙城 (6) wait for
// better art (docs/notes/m9-check.md).
// M10: 苍月岛 town 5 + shops B351-B356, 尸魔洞 D2051-D2053, 骨魔洞 D2061-D2067, 牛魔寺庙 D2070-D2079
// (D2074, D2077: no-gate copies), 魔龙城 (16 maps). 尸魔/骨魔 mon15 appr 142..148 remap onto packed skeleton/zombie art.
// 幻境 H001-H010 (not Delphi data, shared/game/huanjing.ts): copies of shipped maps; the pipeline copies the files.
export const CLIENT_MAPS = [
  '0', '1', '2', '3', '0100', '0101', '0102', '0103', '0104', '0105', '0106', '0107', '0108', '0109', '0110', '0111',
  '0112', '0113', '0114', '0115', '0116', '0117', '0118', '0119', '0120', '0121', '0122', '0123', '0124', '0125',
  '0126', '0127', '0128', '0129', '0130', '0131', '0132', '0133', '0134', '0135', '0136', '0137', '0138', '0139',
  '0140', '0141', '0142', '0143', '0144', '0145', '0146', '0147', '0148', '0149', '0150', '0151', '0152', '0153',
  '0154', '0155', '0156', '0157', '0158', '0159', '0160', '0161', '0162', '01132', '01141', '01142', '01152', 'D001',
  'D002', 'D003', 'D011', 'D012', 'D021', 'D022', 'D023', 'D024', 'D032', 'D033', 'D042', 'D043', 'D052', 'D053',
  'D401', 'D402', 'D403', 'D404', 'D405', 'D406', 'D411', 'D412', 'D413', 'D414', 'D415', 'D416', 'D421', 'D422',
  'D501', 'D502', 'D503', 'D504', 'D505', 'D5061', 'D5062', 'D5063', 'D5064', 'D5065', 'D5066', 'D5067', 'D5068',
  'D5069', 'D5071', 'D5072', 'D5073', 'D5074', 'D511', 'D512', 'D513', 'D514', 'D515', 'D601', 'D602', 'D603',
  'D604', 'D605', 'D606', 'D607', 'D608', 'D609', 'D610', 'D611', 'D612', 'D613', 'D614', 'D615', 'D616', 'D617',
  'D618', 'D701', 'D710', 'D711', 'D712', 'D713', 'D714', 'D715', 'D716', 'D71601', 'D71602', 'D71603', 'D71604',
  'D71605', 'D71606', 'D71607', 'D71608', 'D71609', 'D71610', 'D71611', 'D71612', 'D71613', 'D71614', 'D71615',
  'D71616', 'D71617', 'D71618', 'D71619', 'D71620', 'D71621', 'D71622', 'D71623', 'D71624', 'D71625', 'D71650',
  'D71651', 'D71652', 'D71653', 'D717', 'DM001', 'DM002', 'DM011', 'E001', 'E002', 'E401', 'E402', 'E403', 'E404',
  'E601', 'E602', 'E603', 'E604', 'E605', 'E701', 'E702', 'E703', 'Q004', 'R001', 'T1341', 'T1342', '11', '1001',
  '1002', '1003', '1004', '1005', '1006', '1007', '10123', 'T1343', '12', 'D10011', 'D10012', 'D10013', 'D1002',
  'D10031', 'D10032', 'D1004', 'D10051', 'D10052', 'D10061', 'D10062', '4', 'D2001', 'D2002', 'D2003', 'D2004',
  'D2005', 'D2006', 'D2007', 'D2008', 'D2009', 'D2010', 'D2011', 'D2012', 'D2013', 'B341', 'B342', 'B345', 'B343',
  'B344', 'B346', 'B347', 'D10071',
  '5', 'B351', 'B352', 'B353', 'B354', 'B355', 'B356', 'D2051', 'D2052', 'D2053', 'D2061', 'D2062', 'D2063', 'D2064', 'D2067',
  'D2070', 'D2071', 'D2072', 'D2073', 'D2074', 'D2075', 'D2076',
  'D2077', 'D2078', 'D2079', '6', '61', '62', '63', '64', '65', '66', '611', '612', '613', '621', '622', '631', '632',
  'GA1', 'B357',
  'H001', 'H002', 'H003', 'H004', 'H005', 'H006', 'H007', 'H008', 'H009', 'H010',
] as const;
