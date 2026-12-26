// Message idents. Numbers are the Delphi values (Common/Grobal2.pas, line in comments).
// mir2-web custom idents use 60000-60999 (Delphi sends those as raw strings, not as TDefaultMessage).

// Client -> server
export const CM_QUERYCHR = 100; // :114
export const CM_NEWCHR = 101; // :115
export const CM_DELCHR = 102; // :116
export const CM_SELCHR = 103; // :117
export const CM_IDPASSWORD = 2001; // :171
export const CM_ADDNEWUSER = 2002; // :172
export const CM_TURN = 3010; // :177
export const CM_WALK = 3011; // :178
export const CM_RUN = 3013; // :180

// Server -> client
export const SM_TURN = 10; // :199
export const SM_WALK = 11; // :200
export const SM_RUN = 13; // :202
export const SM_DISAPPEAR = 30; // :220
export const SM_USERNAME = 42; // :228
export const SM_LOGON = 50; // :234
export const SM_NEWMAP = 51; // :235
export const SM_MAPDESCRIPTION = 54; // :238
export const SM_SERVERCONFIG = 5007; // :429 (body: TClientConf, clientConf.ts)
export const SM_PASSWD_FAIL = 503; // :258
export const SM_NEWID_SUCCESS = 504; // :259
export const SM_NEWID_FAIL = 505; // :260
export const SM_QUERYCHR = 520; // :263
export const SM_NEWCHR_SUCCESS = 521; // :264
export const SM_NEWCHR_FAIL = 522; // :265
export const SM_DELCHR_SUCCESS = 523; // :266
export const SM_DELCHR_FAIL = 524; // :267
export const SM_STARTPLAY = 525; // :268
export const SM_STARTFAIL = 526; // :269
export const SM_PASSOK_SELECTSERVER = 529; // :272

// mir2-web custom range
export const CUSTOM_IDENT_MIN = 60000;
/** Delphi '+GOOD/<tick>' (sSTATUS_GOOD, Common/Grobal2.pas:1335): the last CM_TURN/CM_WALK/CM_RUN was accepted (ObjBase.pas:4916, 4964, 5067). */
export const SM_ACTION_GOOD = 60001;
/** Delphi '+FAIL/<tick>' (sSTATUS_FAIL, Common/Grobal2.pas:1336): rejected; the client snaps back (ClMain.pas:4005-4011). */
export const SM_ACTION_FAIL = 60002;

// M2 (fight). Line numbers: Common/Grobal2.pas.
export const CM_PICKUP = 1001; // :124
export const CM_HIT = 3014; // :181
export const CM_HEAVYHIT = 3015; // :182
export const CM_BIGHIT = 3016; // :183
export const SM_HIT = 14; // :203
export const SM_HEAVYHIT = 15; // :204
export const SM_BIGHIT = 16; // :205
export const SM_STRUCK = 31; // :221
export const SM_DEATH = 32; // :222
export const SM_NOWDEATH = 34; // :224
export const SM_WINEXP = 44; // :230
export const SM_LEVELUP = 45; // :231
export const SM_ABILITY = 52; // :236
export const SM_HEALTHSPELLCHANGED = 53; // :237
export const SM_SYSMESSAGE = 100; // :241
export const SM_ADDITEM = 200; // :247
export const SM_BAGITEMS = 201; // :248
export const SM_ITEMSHOW = 610; // :281
export const SM_ITEMHIDE = 611; // :282
export const SM_GOLDCHANGED = 653; // :313
export const SM_SUBABILITY = 752; // :368

// M3 (character). Line numbers: Common/Grobal2.pas.
export const CM_DROPITEM = 1000; // :123
export const CM_TAKEONITEM = 1003; // :125
export const CM_TAKEOFFITEM = 1004; // :126
export const CM_EAT = 1006; // :128
export const CM_SOFTCLOSE = 1009; // :121
export const CM_DROPGOLD = 1016; // :138
export const SM_FEATURECHANGED = 41; // :227
export const SM_DROPITEM_SUCCESS = 600; // :278
export const SM_DROPITEM_FAIL = 601; // :279
export const SM_TAKEON_OK = 615; // :288
export const SM_TAKEON_FAIL = 616; // :289
export const SM_TAKEOFF_OK = 619; // :290
export const SM_TAKEOFF_FAIL = 620; // :291
export const SM_SENDUSEITEMS = 621; // :292
export const SM_WEIGHTCHANGED = 622; // :293
export const SM_EAT_OK = 635; // :296
export const SM_EAT_FAIL = 636; // :297
export const SM_DELITEMS = 709; // Grobal2.pas:357
export const SM_CHARSTATUSCHANGED = 657; // :317

// M4 (skills). Line numbers: Common/Grobal2.pas.
export const CM_MAGICKEYCHANGE = 1008; // :130
export const CM_SPELL = 3017; // :184
export const CM_POWERHIT = 3018; // :185
export const CM_LONGHIT = 3019; // :186
export const CM_WIDEHIT = 3024; // :188
export const CM_FIREHIT = 3025; // :189
export const SM_RUSH = 6; // :195
export const SM_RUSHKUNG = 7; // :196
export const SM_FIREHIT = 8; // :197
export const SM_BACKSTEP = 9; // :198
export const SM_SPELL = 17; // :206
export const SM_POWERHIT = 18; // :207
export const SM_LONGHIT = 19; // :208
export const SM_DIGUP = 20; // :209
export const SM_WIDEHIT = 24; // :213
export const SM_DELITEM = 202; // :249
export const SM_ADDMAGIC = 210; // :251
export const SM_SENDMYMAGIC = 211; // :252
export const SM_DELMAGIC = 212; // :253
export const SM_MAGICFIRE = 638; // :299
export const SM_MAGICFIRE_FAIL = 639; // :300
export const SM_MAGIC_LVEXP = 640; // :301
export const SM_DURACHANGE = 642; // :302
export const SM_SHOWEVENT = 804; // :392
export const SM_HIDEEVENT = 805; // :393
export const SM_SPACEMOVE_HIDE2 = 806; // :394
export const SM_SPACEMOVE_SHOW2 = 807; // :395
export const SM_OPENHEALTH = 1100; // :399
export const SM_CLOSEHEALTH = 1101; // :400
/**
 * Delphi sends the warrior skill flags as raw strings '+PWR', '+LNG', '+ULNG', '+WID', '+UWID', '+FIR'
 * (ObjBase.pas:8818, 9126-9168; client ClMain.pas:4232-4262). mir2-web sends one message with Param = SKILL_FLAG_*.
 */
export const SM_SKILL_FLAG = 60003;
export const SKILL_FLAG_PWR = 1;
export const SKILL_FLAG_LNG = 2;
export const SKILL_FLAG_ULNG = 3;
export const SKILL_FLAG_WID = 4;
export const SKILL_FLAG_UWID = 5;
export const SKILL_FLAG_FIR = 6;

/** Ground event types (Common/Grobal2.pas:98-103). */
export const ET_DIGOUTZOMBI = 1;
export const ET_PILESTONES = 3;
export const ET_HOLYCURTAIN = 4;
export const ET_FIRE = 5;
export const ET_SCULPEICE = 6;

// M5 (towns: NPC shops, repair, storage, chat, group, map gates). Line numbers: Common/Grobal2.pas.
export const RCC_MERCHANT = 50; // :616

export const CM_CLICKNPC = 1010; // :132
export const CM_MERCHANTDLGSELECT = 1011; // :133
export const CM_MERCHANTQUERYSELLPRICE = 1012; // :134
export const CM_USERSELLITEM = 1013; // :135
export const CM_USERBUYITEM = 1014; // :136
export const CM_USERGETDETAILITEM = 1015; // :137
export const CM_GROUPMODE = 1019; // :141
export const CM_CREATEGROUP = 1020; // :142
export const CM_ADDGROUPMEMBER = 1021; // :143
export const CM_DELGROUPMEMBER = 1022; // :144
export const CM_USERREPAIRITEM = 1023; // :145
export const CM_MERCHANTQUERYREPAIRCOST = 1024; // :146
export const CM_USERSTORAGEITEM = 1031; // :153
export const CM_USERTAKEBACKSTORAGEITEM = 1032; // :154
export const CM_SAY = 3030; // :190

export const SM_HEAR = 40; // :226
export const SM_WHISPER = 103; // :244
export const SM_GUILDMESSAGE = 104; // :245
export const SM_CHANGEMAP = 634; // :295
export const SM_MERCHANTSAY = 643; // :303
export const SM_MERCHANTDLGCLOSE = 644; // :304
export const SM_SENDGOODSLIST = 645; // :305
export const SM_SENDUSERSELL = 646; // :306
export const SM_SENDBUYPRICE = 647; // :307
export const SM_USERSELLITEM_OK = 648; // :308
export const SM_USERSELLITEM_FAIL = 649; // :309
export const SM_BUYITEM_SUCCESS = 650; // :310
export const SM_BUYITEM_FAIL = 651; // :311
export const SM_SENDDETAILGOODSLIST = 652; // :312
export const SM_GROUPMODECHANGED = 659; // :319
export const SM_CREATEGROUP_OK = 660; // :320
export const SM_CREATEGROUP_FAIL = 661; // :321
export const SM_GROUPADDMEM_OK = 662; // :322
export const SM_GROUPDELMEM_OK = 663; // :323
export const SM_GROUPADDMEM_FAIL = 664; // :324
export const SM_GROUPDELMEM_FAIL = 665; // :325
export const SM_GROUPCANCEL = 666; // :326
export const SM_GROUPMEMBERS = 667; // :327
export const SM_SENDUSERREPAIR = 668; // :328
export const SM_USERREPAIRITEM_OK = 669; // :329
export const SM_USERREPAIRITEM_FAIL = 670; // :330
export const SM_SENDREPAIRCOST = 671; // :331
export const SM_SENDUSERSTORAGEITEM = 700; // :348
export const SM_STORAGE_OK = 701; // :349
export const SM_STORAGE_FULL = 702; // :350
export const SM_STORAGE_FAIL = 703; // :351
export const SM_SAVEITEMLIST = 704; // :352
export const SM_TAKEBACKSTORAGEITEM_OK = 705; // :353
export const SM_TAKEBACKSTORAGEITEM_FAIL = 706; // :354
export const SM_TAKEBACKSTORAGEITEM_FULLBAG = 707; // :355
export const SM_AREASTATE = 766; // :374
export const SM_MENU_OK = 767; // :375
export const SM_SPACEMOVE_HIDE = 800; // :388
export const SM_SPACEMOVE_SHOW = 801; // :389

// M6 (social & late game: deal, guilds, PK, castle siege, M6 monsters, minimap). Line numbers: Common/Grobal2.pas.
export const CM_DEALTRY = 1025; // :147
export const CM_DEALADDITEM = 1026; // :148
export const CM_DEALDELITEM = 1027; // :149
export const CM_DEALCANCEL = 1028; // :150
export const CM_DEALCHGGOLD = 1029; // :151
export const CM_DEALEND = 1030; // :152
export const CM_WANTMINIMAP = 1033; // :155
/** Ctrl + right-click on a player: Recog = its id, Param/Tag = its cell (ClMain.pas:2762-2775). */
export const CM_QUERYUSERSTATE = 82; // :109
/** The answer: the player's look, name, guild and worn items (ObjBase.pas:15979-16057). */
export const SM_SENDUSERSTATE = 751; // :367
export const CM_OPENGUILDDLG = 1035; // :157
export const CM_GUILDHOME = 1036; // :158
export const CM_GUILDMEMBERLIST = 1037; // :159
export const CM_GUILDADDMEMBER = 1038; // :160
export const CM_GUILDDELMEMBER = 1039; // :161
export const CM_GUILDUPDATENOTICE = 1040; // :162
export const CM_GUILDUPDATERANKINFO = 1041; // :163
export const CM_GUILDALLY = 1044; // :166
export const CM_GUILDBREAKALLY = 1045; // :167

export const SM_DIGDOWN = 21; // :210
export const SM_FLYAXE = 22; // :211
export const SM_LIGHTING = 23; // :212
export const SM_ALIVE = 27; // :217
export const SM_CHANGENAMECOLOR = 656; // :316
export const SM_DEALMENU = 673; // :332
export const SM_DEALTRY_FAIL = 674; // :333
export const SM_DEALADDITEM_OK = 675; // :334
export const SM_DEALADDITEM_FAIL = 676; // :335
export const SM_DEALDELITEM_OK = 677; // :336
export const SM_DEALDELITEM_FAIL = 678; // :337
export const SM_DEALCANCEL = 681; // :338
export const SM_DEALREMOTEADDITEM = 682; // :339
export const SM_DEALREMOTEDELITEM = 683; // :340
export const SM_DEALCHGGOLD_OK = 684; // :341
export const SM_DEALCHGGOLD_FAIL = 685; // :342
export const SM_DEALREMOTECHGGOLD = 686; // :343
export const SM_DEALSUCCESS = 687; // :344
export const SM_READMINIMAP_OK = 710; // :358
export const SM_READMINIMAP_FAIL = 711; // :359
export const SM_716 = 716; // :364
export const SM_CHANGEGUILDNAME = 750; // :366
export const SM_OPENGUILDDLG = 753; // :369
export const SM_OPENGUILDDLG_FAIL = 754; // :370
export const SM_SENDGUILDMEMBERLIST = 756; // :371
export const SM_GUILDADDMEMBER_OK = 757; // :372
export const SM_GUILDADDMEMBER_FAIL = 758; // :373
export const SM_GUILDDELMEMBER_OK = 759; // :374
export const SM_GUILDDELMEMBER_FAIL = 760; // :375
export const SM_GUILDRANKUPDATE_FAIL = 761; // :376
export const SM_BUILDGUILD_OK = 762; // :377
export const SM_BUILDGUILD_FAIL = 763; // :378
export const SM_GUILDMAKEALLY_OK = 768; // :383
export const SM_GUILDMAKEALLY_FAIL = 769; // :384
export const SM_GUILDBREAKALLY_OK = 770; // :385
export const SM_GUILDBREAKALLY_FAIL = 771; // :386

// M10: 炼药 and 武器修炼 (ObjNpc.pas MakeDurg / UpgradeWapon). Line numbers: Common/Grobal2.pas.
export const CM_USERMAKEDRUGITEM = 1034; // :156
export const SM_SENDUSERMAKEDRUGITEMLIST = 712; // :360
export const SM_MAKEDRUG_SUCCESS = 713; // :361
export const SM_MAKEDRUG_FAIL = 714; // :362
export const SM_BREAKWEAPON = 1102; // :402

/** SM_AREASTATE Recog bitmask (ObjBase.pas:4469-4476, DrawScrn.pas:388). */
export const AREA_FIGHT = 1;
export const AREA_SAFE = 2;
export const AREA_FREEPK = 4;

/** Player attack modes (M2Share.pas:114-118 THumAttackMode). */
export const HAM_ALL = 0;
export const HAM_PEACE = 1;
export const HAM_GROUP = 2;
export const HAM_GUILD = 3;
export const HAM_PKATTACK = 4;

// Not Delphi: the market 寄售 at the warehouse keepers (server game/market.ts, client ui/menuDlg.ts market modes).
/** Recog npc id, Param kind (MARKET_KIND_NAMES index, or MARKET_MINE), Tag page. */
export const CM_MARKET_LIST = 9001;
/** Recog npc id, Param/Tag makeIndex lo/hi, body = the price the buyer saw (a changed price is refused). */
export const CM_MARKET_BUY = 9002;
/** Recog npc id, Param/Tag makeIndex lo/hi, body = `price` (decimal). */
export const CM_MARKET_SELL = 9003;
/** Recog npc id, Param/Tag makeIndex lo/hi: take a listing back. */
export const CM_MARKET_TAKEBACK = 9004;
/**
 * Not Delphi (自动魔法盾 lock, user request 2026-12-07): Param 1 = the client's auto Magic Shield toggle is on (the server
 * then keeps a running shield from counting down or losing time to hits), 0 = off.
 */
export const CM_SHIELD_LOCK = 9005;
/**
 * Not Delphi (自动喝药, the bot window's 刷怪 tab): the server drinks from the bag when HP is below Param percent or MP
 * below Tag percent (0 = off).
 */
export const CM_AUTO_POTION = 9006;
/**
 * Not Delphi (自动挂机, the bot window's 刷怪 tab): Recog bit 0 = enabled (1/0), Param = low-HP escape percent (0 = off).
 */
export const CM_AUTO_HUNT = 9007;
/** Recog npc id, Param kind, Tag page, Series pages; body = JSON MarketListBody. */
export const SM_MARKET_LIST = 9101;
/** Recog npc id: open the sell box in market mode. */
export const SM_MARKET_SELLBOX = 9102;
/** Recog npc id, Param 1 ok / 0 fail: the answer to CM_MARKET_SELL (ok = the item is listed). */
export const SM_MARKET_SELL_RESULT = 9103;
/** Not Delphi (自动挂机): Param 1 = on, 0 = off; optional UTF-8 reason text in body. */
export const SM_AUTO_HUNT = 9104;
