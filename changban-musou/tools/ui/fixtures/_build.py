#!/usr/bin/env python3
"""Writes the UI-preview fixture JSON (index, heroes, weapons, campaigns).

Pure Python, no engine, no network. Run:  python3 _build.py
Output goes next to this file: index.json, heroes/, weapons/, campaigns/.
"""
import json
import os
import shutil

HERE = os.path.dirname(os.path.abspath(__file__))
REAL_INDEX = os.path.join(HERE, "..", "..", "..", "next", "game", "data", "index.json")

MOVE_IDS = ["L1", "L2", "L3", "L4", "L5", "H1", "H2", "H3", "H4", "H5", "JL", "JH", "DA", "MU", "MF"]

# ---------------------------------------------------------------------------
# HEROES
# (id, name, name_cn, courtesy, kingdom, gender, title, bio, (start, win, defeat),
#  (hp, atk, def, speed, musou), difficulty, height, stance, element,
#  (main, accent, metal, trim, fx, fx2), "15 move names separated by |")
# ---------------------------------------------------------------------------
HEROES = [
    # ------------------------------------------------------------------ SHU
    ("zhao_yun", "Zhao Yun", "趙雲", "Zilong", "shu", "m",
     "The Dragon of Changshan",
     "Zhao Yun came from Changshan in Zhending and served Gongsun Zan before he joined Liu Bei. At Changban in 208 he rode through Cao Cao's army to bring the infant Liu Shan and Lady Gan to safety. He served Shu with calm loyalty until his death in 229.",
     ("Changban is not lost while I still stand.", "The young lord is safe. That is enough.", "Forgive me, my lord. I did not reach you."),
     (100, 1.0, 1.0, 6.6, 1.0), 1, 1.0, "one", "none",
     ("#e8e8e4", "#1c3f7a", "#c9d2de", "#c8923a", "#9fc4ff", "#ffffff"),
     "Swallow Dart|Reed Thrust|Twin Stitch|Ford Crossing|Rising Wake|Gale Lift|Breaker Pole|Crane Sweep|Falling Star|Changshan Turn|Skyward Prick|Plunging Fang|Slipstream Lance|Whirling Mane|Sundered Ground"),
    ("guan_yu", "Guan Yu", "關羽", "Yunchang", "shu", "m",
     "Guardian of the Oath",
     "Guan Yu fled his home after a killing and swore brotherhood with Liu Bei and Zhang Fei. Cao Cao held him for a time, yet he slew Yan Liang at Baima and went back to Liu Bei. In 219 he flooded the Han at Fancheng, then lost Jing Province and his life to Wu.",
     ("My oath was made in a peach garden, and it holds.", "Let the wine be poured. The road is long yet.", "I kept my word. Let my brothers keep theirs."),
     (130, 1.2, 1.1, 6.0, 1.1), 2, 1.12, "two", "none",
     ("#2f6b3a", "#1d4527", "#b9c4b4", "#d4a73c", "#66e08a", "#e9ffd0"),
     "Moon Draw|Autumn Edge|Long Cut|Reaping Arc|Beard Sweep|Heavy Moon|Gate Splitter|Tiger Cleave|Jade Wheel|Unbent Crescent|Falling Leaf|Mountain Drop|Red Hare Rush|Green Eddy|Eastward River"),
    ("zhang_fei", "Zhang Fei", "張飛", "Yide", "shu", "m",
     "Roar of Changban Bridge",
     "Zhang Fei, a man of Zhuo Commandery, swore brotherhood with Liu Bei and Guan Yu and fought beside them for decades. At Changban in 208 he held the bridge with a few riders and stared down Cao Cao's pursuit. Two of his own officers murdered him in camp in 221.",
     ("Who dares cross this bridge? Come and see!", "Ha! Is that all the army they sent?", "Tell my brothers I held as long as I could."),
     (140, 1.25, 1.15, 5.9, 1.0), 2, 1.13, "two", "none",
     ("#2d2d33", "#3d6b45", "#8a8f95", "#b88a3a", "#ffd35a", "#fff1b8"),
     "Snake Jab|Coil Strike|Bellow Thrust|Bridge Hold|Thunder Step|Brute Heave|Bull Toss|River Slam|Wall Breaker|Roaring Spiral|Leaping Fang|Boulder Fall|Charging Ox|Drum Storm|Changban Bridge Roar"),
    ("zhuge_liang", "Zhuge Liang", "諸葛亮", "Kongming", "shu", "m",
     "The Sleeping Dragon of Longzhong Hills",
     "Zhuge Liang farmed near Longzhong until Liu Bei called on him three times in 207. He planned the alliance with Wu, ran the Shu state as chancellor, and led army after army north against Wei. He fell sick in camp on the Wuzhang Plains and died there in 234.",
     ("Every wind answers to a plan made early.", "It went as the chart said. Rest now.", "The scroll is unfinished. Another must write it."),
     (82, 0.9, 0.8, 6.3, 1.4), 4, 0.98, "fan", "wind",
     ("#e9efe2", "#3d7a55", "#d3dccb", "#d9b45a", "#8affc9", "#e8fff4"),
     "Feather Flick|Silk Breeze|Crane Fan|Star Chart|Cloud Weave|Gust Press|Eight Winds|Hidden Gate|Borrowed Gale|Sleeping Tempest|Drifting Plume|Dragon Glide|Whispering Step|Array of Eight|East Wind Rises"),
    ("ma_chao", "Ma Chao", "馬超", "Mengqi", "shu", "m",
     "Brocade Rider of Xiliang",
     "Ma Chao was the son of the Xiliang warlord Ma Teng and fought with the cavalry of the western frontier. In 211 he rose against Cao Cao and lost at the Wei River. He later joined Liu Bei, who made him a senior general of Shu until Ma Chao died in 222.",
     ("The western riders do not wait for orders!", "Say it in Chang'an: Ma Chao still rides.", "My father's land... I could not hold it."),
     (105, 1.15, 0.95, 7.3, 1.0), 3, 1.04, "one", "ice",
     ("#cfd8d2", "#2f6a4a", "#e1e6ea", "#d8b04c", "#b6f2ff", "#ffffff"),
     "Western Jab|Flint Spark|Brocade Lash|Lance Flurry|Steppe Return|Bolt Heave|Saddle Sweep|Dust Splitter|Silver Rain|Charge of Xiliang|Hawk Pounce|Thunderhead Drop|Hoofbeat Dash|Storm Rider|Wei River Fury"),
    ("huang_zhong", "Huang Zhong", "黃忠", "Hansheng", "shu", "m",
     "Archer of Mount Dingjun",
     "Huang Zhong began as an officer in Jing Province under Liu Biao and joined Liu Bei when he took the south. Despite his gray hair he led the charge at Mount Dingjun in 219 and killed Xiahou Yuan. He was named General of the Rear soon after, and he died in 220.",
     ("Age is only a long draw. I am not done.", "One arrow, one old man, and the drums were enough.", "The bow felt heavy today, my lord."),
     (112, 1.2, 0.95, 5.9, 1.1), 3, 1.02, "bow", "fire",
     ("#6c5a3a", "#3a5f33", "#a39a86", "#c9a24a", "#ffb347", "#ffe3a8"),
     "Quiet Draw|Twin Arrow|Triple Notch|Old Hand|Veteran Volley|Heavy Shaft|Pinning Shot|Gate Piercer|Rain of Cinders|Hundred Paces|Falling Hawk|Roof Shot|Hillside Dodge|Ember Barrage|Dingjun Drumbeat"),
    ("liu_bei", "Liu Bei", "劉備", "Xuande", "shu", "m",
     "Founder of Shu-Han",
     "Liu Bei, a distant Han heir, sold sandals with his mother before he took up arms against the Yellow Turbans. With Guan Yu and Zhang Fei as his sworn brothers, he wandered between warlords for decades and lost nearly every base he built. Zhuge Liang's plans won him Jing and Yi provinces, and in 221 he took the imperial title. He lost his army at Yiling and died at Baidi in 223.",
     ("I have no power but my people's trust.", "Thank you, all of you. We have come far.", "Do not mourn for me. Look after the people."),
     (110, 1.0, 1.1, 6.4, 1.2), 2, 1.0, "dual", "light",
     ("#3f8a4f", "#e3c15a", "#cfd6c8", "#e8c860", "#ffe58a", "#fffbe6"),
     "Gentle Cross|Peach Petal|Mending Cut|Open Hand|Sworn Pair|Virtue Blow|Banner Slash|Kindly Crash|Refuge Wheel|Han Heir Descent|Lantern Hop|Twin Beam Drop|Shelter Dash|Garden Oath|People's Dawn"),
    ("huang_yueying", "Huang Yueying", "黃月英", "", "shu", "f",
     "The Inventor Who Wed the Sleeping Dragon",
     "Huang Yueying, daughter of Huang Chengyan of Mianyang, was said to be plain of face but sharp of mind. She married Zhuge Liang, and later tales credit her with wooden oxen and clever machines. Her real name is lost; Yueying comes from tradition.",
     ("A gear and a good idea beat a thousand swords.", "Told you: the gears were right.", "My machines will outlast me. Keep them well."),
     (86, 0.95, 0.85, 6.9, 1.3), 4, 0.93, "bow", "lightning",
     ("#7ab06c", "#d7b24a", "#c0c8b8", "#e6c35c", "#fff08a", "#ffffe0"),
     "Clockwork Tick|Bolt Pair|Cog Spin|Repeater Burst|Gear Fan|Wooden Ox Ram|Latch Snap|Spring Volley|Iron Locust|Gliding Bolt|Kite Hop|Plummet Gear|Tinker Slide|Engine Rain|Grand Mechanism"),
    ("zhurong", "Zhurong", "祝融", "", "shu", "f",
     "Fire Queen of the Southern Tribes",
     "Zhurong is a figure of the Nanman lands, wife of King Meng Huo in the novel and said to descend from the fire god. She throws flying knives and fights Zhuge Liang's army in the southern campaign of 225. Captured and freed, she backs her husband to the end.",
     ("The fire god's child walks into your camp!", "My knives are still warm. Who is next?", "Burn on, fire. I will rest in your coals."),
     (96, 1.1, 0.9, 7.0, 1.2), 3, 0.97, "dual", "fire",
     ("#b4472a", "#2f6a3a", "#c18b52", "#e3b04b", "#ff7a30", "#ffd27a"),
     "Ember Toss|Cinder Fan|Spark Loop|Hearth Flick|Wild Cartwheel|Torch Spin|Blaze Ring|Scorch Line|Kiln Burst|Ash Rose|Flame Vault|Coal Drop|Fire Skip|Whirling Pyre|Ancestor's Blaze"),
    ("meng_huo", "Meng Huo", "孟獲", "", "shu", "m",
     "King of the Nanman",
     "Meng Huo was a chieftain of the southwest, respected by settlers and tribes alike. When Yong Kai rebelled in 225, Zhuge Liang marched south and, in the novel, captured him seven times and freed him each time. After the seventh release he submitted for good.",
     ("A king of the south yields to no one!", "Ha! The jungle cares for its own.", "Captured again. Fine. Bring the wine."),
     (135, 1.3, 1.2, 5.8, 0.9), 3, 1.15, "fist", "poison",
     ("#4d5f2e", "#7a4a28", "#b0a68a", "#cfa04a", "#9be05a", "#e3ffc0"),
     "Bone Knuckle|Jungle Hook|Rough Cross|Boar Rush|Mud Crusher|Tusk Heave|Elephant Step|Drum Pound|Venom Bloom|Marsh Quake|Vine Leap|Canopy Fall|Beast Charge|Wild Whirl|Seventh Release"),

    # ------------------------------------------------------------------ WEI
    ("cao_cao", "Cao Cao", "曹操", "Mengde", "wei", "m",
     "Hero of a Chaotic Age",
     "Cao Cao rose from a eunuch's grandson to master of the Han court, and Xu Shao is said to have called him a minister in peace and a hero in chaos. He fought Dong Zhuo and the Yellow Turbans, took the emperor in hand, and crushed Yuan Shao at Guandu in 200. His fleet failed at Red Cliffs in 208, which halted his push south. A poet and a general, he became King of Wei and died in 220.",
     ("I will bend this age to my will or break it.", "Heaven favors the one who acts first.", "Poems outlive empires. Write mine well."),
     (108, 1.1, 1.05, 6.5, 1.2), 3, 0.95, "one", "lightning",
     ("#1f3d72", "#1a2646", "#c8d0dc", "#b9c4d6", "#78b4ff", "#e4f0ff"),
     "Quick Verdict|Rival's Edge|Ledger Cut|Hawk Flick|Poet's Flourish|Command Slash|Tyrant's Wedge|Banner Crush|Throne Climb|Sovereign Arc|Falcon Drop|Ruler's Dive|Gambit Dash|Gathering Storm|Ambition Unbound"),
    ("xiahou_dun", "Xiahou Dun", "夏侯惇", "Yuanrang", "wei", "m",
     "The One-Eyed General",
     "Xiahou Dun was a kinsman of Cao Cao and one of his earliest and most trusted generals. He lost his left eye to an arrow in the fight against Lu Bu in 198. Cao Cao rewarded his loyalty with high rank, and he served as a senior general until he died in 220.",
     ("My eye is gone, my sword is not!", "Flesh of my flesh. Let them remember it.", "Tell Mengde I held to the end."),
     (120, 1.15, 1.1, 6.3, 1.0), 2, 1.05, "one", "none",
     ("#2a4a7f", "#333b4f", "#aab4c4", "#aab6c8", "#5c9cff", "#cfe2ff"),
     "Half-Sight Cut|Blind-Side Chop|Hard Edge|Short Hack|Stubborn Turn|Iron Heel|Lean Cleave|Furnace Strike|Torn Banner|Spent Arrow|Raven Hop|Cliff Drop|Veteran Lunge|Grim Carousel|Unflinching Rage"),
    ("zhang_liao", "Zhang Liao", "張遼", "Wenyuan", "wei", "m",
     "Terror of Xiaoyao Ford",
     "Zhang Liao served Ding Yuan, Dong Zhuo, and Lu Bu before he surrendered to Cao Cao at Xiapi in 198. In 215, with some eight hundred picked men, he sallied out of Hefei and broke Sun Quan's far larger camp. Wu soldiers feared his name for years.",
     ("Eight hundred is enough if the gate is open.", "Let Wu remember who rode through their camp.", "The ford is behind me... carry on."),
     (104, 1.1, 1.0, 7.2, 1.0), 3, 1.03, "two", "wind",
     ("#2c5a9a", "#172c52", "#d4dce8", "#c7d2e2", "#6ee0ff", "#e1fbff"),
     "Sortie Thrust|Ford Rider|Narrow Pass|Halberd Fan|Night Raider|Charge Splitter|Wing Blade|Crescent Rake|Fear Maker|Sweeping Gallop|Spear Bird|Hawk Plunge|Xiaoyao Dash|Gate Hurricane|Eight Hundred Strong"),
    ("xu_chu", "Xu Chu", "許褚", "Zhongkang", "wei", "m",
     "The Tiger Fool",
     "Xu Chu was a farmer of Qiao County who raised a militia against bandits before he joined Cao Cao. His strength earned him the nickname Tiger Fool and a post as bodyguard. At Tong Gate in 211 he shielded Cao Cao from Ma Chao's riders and rowed him across.",
     ("Come, I will pull your horse by the tail!", "Heh. Lord Cao is safe. Good.", "Strong men fall too. Look after my lord."),
     (138, 1.3, 1.2, 5.8, 0.9), 2, 1.15, "two", "none",
     ("#3a4a66", "#8d99ad", "#99a3b3", "#b3bfd0", "#82a8e8", "#dbe6ff"),
     "Tiger Swing|Bull Tail|Plain Chop|Big Lumber|Bare Chest|Boulder Smash|Ox Flip|Earth Cracker|Wall Shove|Brute Windmill|Heavy Hop|Tiger Fall|Fool's Charge|Berserk Spin|Tiger Unleashed"),
    ("dian_wei", "Dian Wei", "典韋", "", "wei", "m",
     "Guardian of Wancheng",
     "Dian Wei was a huge man of Chenliu who joined Cao Cao's guard after he showed his strength with a pair of heavy halberds. In 197 Zhang Xiu's surprise attack struck the camp at Wancheng. Dian Wei held the gate while Cao Cao escaped, and he died of his wounds.",
     ("No one crosses this gate. No one.", "The gate still stands. So do I.", "Go, my lord. I will hold the door."),
     (132, 1.25, 1.15, 6.0, 0.9), 3, 1.12, "dual", "none",
     ("#232f4a", "#5a6c8f", "#8b96aa", "#a7b3c6", "#6b88ff", "#d3dcff"),
     "Gate Post|Twin Hooks|Door Bar|Iron Hinge|Stubborn Stand|Axe Hammer|Pillar Drop|Bodyguard Wall|Wide Gate|Last Door|Leaping Hatchet|Anchor Fall|Barrel Roll|Twin Cyclone|Guard Unto Death"),
    ("xu_huang", "Xu Huang", "徐晃", "Gongming", "wei", "m",
     "Axe of Hedong",
     "Xu Huang began under Yang Feng and guarded the emperor on his flight before he turned to Cao Cao in 196. In 200 he burned a Yuan grain convoy during the long fight at Guandu. In 219 he led the relief of Fancheng and drove Guan Yu back.",
     ("A fine axe cuts straight through grain and banner.", "The camp is burning. Good work.", "I fought where I was needed. No regrets."),
     (118, 1.2, 1.05, 6.1, 1.0), 3, 1.07, "two", "fire",
     ("#34608f", "#1e3250", "#bcc8d6", "#9fb0c6", "#63b5f0", "#d7efff"),
     "Wedge Cut|Grain Burner|Cleaving Arc|Hedong Swing|Splitting Maul|Heavy Chop|Timber Fall|Log Roll|Spoke Breaker|Axe Rain|Hatchet Hop|Maul Plunge|Convoy Raid|Wheel of Iron|Siege Breaker"),
    ("cao_ren", "Cao Ren", "曹仁", "Zixiao", "wei", "m",
     "Shield of Fancheng",
     "Cao Ren was a cousin of Cao Cao who led horsemen early and later became a steady commander of sieges. In 208 he held Jiangling against Zhou Yu for nearly a year. In 219 he defended Fancheng against Guan Yu's flood until Xu Huang arrived.",
     ("Take a place behind me. I am the wall.", "The wall holds. Count the dead after.", "Hold the line. Do not look back at me."),
     (126, 1.0, 1.3, 6.1, 0.9), 2, 1.05, "one", "none",
     ("#4a5d80", "#26344f", "#b7c0cf", "#c1cad8", "#7fa5e6", "#e0eaff"),
     "Shield Edge|Rampart Jab|Stone Wall|Bastion Cut|Hold the Line|Bulwark Bash|Tower Heave|Moat Sweep|Garrison Wheel|Patient Hammer|Parapet Hop|Keystone Drop|Shield Charge|Iron Orbit|Golden Lock Array"),
    ("sima_yi", "Sima Yi", "司馬懿", "Zhongda", "wei", "m",
     "The Patient Hawk",
     "Sima Yi entered Cao Cao's service in 208 and rose under Cao Pi and Cao Rui through caution and patience. He crushed Meng Da and Gongsun Yuan and held Zhuge Liang's armies at Wuzhang in 234. His family later took the throne of Wei and founded the Jin.",
     ("Patience wins what swords cannot.", "I waited. They came. It is done.", "I was not patient enough... for once."),
     (90, 0.9, 0.9, 6.2, 1.4), 5, 0.98, "caster", "dark",
     ("#2b2f55", "#5a4a8a", "#a8aec4", "#c0c4d8", "#9a7aff", "#e2d8ff"),
     "Patient Ink|Shadow Note|Hollow Crow|Cold Sum|Veiled Palm|Dusk Seal|Long Wait|Night Tide|Hidden Hand|Closing Net|Owl Glide|Falling Shade|Mist Walk|Spreading Dusk|Hawk's Patience"),
    ("zhen_ji", "Zhen Ji", "甄姬", "", "wei", "f",
     "Beauty of Yecheng",
     "Lady Zhen of Zhongshan was famed as a beauty, first wife to Yuan Xi and later wife to Cao Pi after Cao Cao took Ye in 204. She bore Cao Rui, who became the second emperor of Wei. She fell from favor and died in 221 by Cao Pi's order.",
     ("The river is cold, but I am not afraid.", "Even a quiet song can end a war.", "Tell the emperor I was true to the end."),
     (84, 0.85, 0.8, 7.0, 1.3), 4, 0.92, "caster", "ice",
     ("#8fb1d9", "#4d6a9a", "#dfe8f2", "#e4ecf6", "#aeeaff", "#ffffff"),
     "Luo Ripple|Frost Sleeve|Silk Whirl|Pearl Drop|Mist Bow|Snow Step|River Curtain|Ice Lotus|Moon Veil|Swan Return|Willow Hop|Glacier Dive|Gliding Hem|Frozen Ballad|Goddess of Luo"),
    ("cai_wenji", "Cai Wenji", "蔡文姬", "Zhaoji", "wei", "f",
     "The Exiled Songstress",
     "Cai Wenji was the learned daughter of Cai Yong and was carried off by Xiongnu raiders after Dong Zhuo's fall. After about twelve years in the north, Cao Cao ransomed her. At his request she wrote out hundreds of her father's lost essays from memory.",
     ("I have wandered far; let me sing it home.", "The notes remember what the people forgot.", "The last verse is yours to write."),
     (82, 0.8, 0.85, 6.6, 1.4), 5, 0.92, "caster", "light",
     ("#7f98c2", "#3f4f78", "#cdd7e6", "#d6dfec", "#c2d8ff", "#fffbe8"),
     "Plucked Note|Low String|Echo Chord|Falling Notes|Quiet Refrain|Bow Across|Sorrow Wave|Homeward Air|Long Lament|Mourning Crash|Reed Glide|Chord Drop|Sliding Pluck|Endless Verse|Eighteen Songs"),

    # ------------------------------------------------------------------- WU
    ("sun_ce", "Sun Ce", "孫策", "Bofu", "wu", "m",
     "The Little Conqueror",
     "Sun Ce, eldest son of Sun Jian, gathered his father's old followers and won Jiangdong with his sworn friend Zhou Yu. By 200 he held much of the lower Yangtze. An assassin's arrow felled him that year, at twenty-five, and his brother Sun Quan took his place.",
     ("Jiangdong is mine, and I will not give it back!", "Brother Gongjin, we did it again!", "Quan, brother... take the river from here."),
     (114, 1.2, 1.0, 7.0, 1.1), 2, 1.04, "two", "none",
     ("#a8321f", "#5a1e14", "#b8855a", "#d99a52", "#ff6a3a", "#ffc79a"),
     "Rash Slash|Young Tiger|Bold Chop|Dawn Edge|Conqueror's Step|Heavy Tide|Jiangdong Cleave|Rampart Smash|Cub's Roar|Shattered Gate|Leaping Cub|Eagle Plunge|Charge Home|Tiger Tempest|Conquest Wave"),
    ("zhou_yu", "Zhou Yu", "周瑜", "Gongjin", "wu", "m",
     "Commander of Red Cliffs",
     "Zhou Yu, born to a noble family of Lujiang, was a friend of Sun Ce from youth and helped him win Jiangdong. His ear for music was so keen that he would turn his head at any wrong note, even after wine. In 208 he led the Wu fleet at Red Cliffs, where Huang Gai's fire ships broke Cao Cao's chained fleet. He fell ill while planning a push into Yi Province and died in 210 at thirty-six.",
     ("A wrong note, and the whole fleet would turn.", "The fire has played its tune. Bow, everyone.", "Why must the sky make Yu, and then Liang?"),
     (96, 1.05, 0.9, 6.7, 1.3), 4, 1.03, "one", "fire",
     ("#b83a2e", "#3b1d2a", "#c49a6e", "#e0b070", "#ff8a3a", "#ffe2a0"),
     "Chord Cut|Soft Cadence|Fire Seed|Clean Pitch|Red Sparks|Flame Crescent|Pyre Arc|Rhythm Break|Ember Waltz|Crimson Crash|Spark Hop|Lantern Fall|Ember Step|Burning Fleet|Red Cliff Aria"),
    ("sun_quan", "Sun Quan", "孫權", "Zhongmou", "wu", "m",
     "Lord of Jiangdong",
     "Sun Quan took his brother's place at eighteen and held the south with the advice of Zhou Yu, Lu Su, and Lu Xun. He allied with Liu Bei at Red Cliffs, then seized Jing Province in 219. He became emperor of Wu in 229 and ruled until 252.",
     ("We hold the river. We hold the south.", "Wu stands another day. Thank you.", "The river is wide... bring me my ministers."),
     (108, 1.0, 1.1, 6.4, 1.1), 2, 1.01, "one", "water",
     ("#8a2b2b", "#1f3a36", "#b48a5c", "#d6a85e", "#ff9a5a", "#ffdcb0"),
     "Steady Cut|Jade Seal|Calm Slash|Purple Beard|Patient Rise|Wide Guard|Riverbank Cut|Tiger Hunter|Throne Press|Wu Rising|Heron Hop|Anchor Drop|Boatman's Rush|Yangtze Wall|Emperor's Tide"),
    ("taishi_ci", "Taishi Ci", "太史慈", "Ziyi", "wu", "m",
     "Archer of Donglai",
     "Taishi Ci was a man of Donglai who became famed as an archer and a loyal fighter. He fought Sun Ce to a standstill at Shenting in 195, was taken, and then gave Sun Ce his full loyalty. He held Haihun for Sun Ce until he died at forty-one in 206.",
     ("A good bow keeps a man's word.", "Look at the post: the arrow is there.", "I came to serve, and I gave all I had."),
     (100, 1.15, 0.9, 6.6, 1.0), 3, 1.05, "bow", "wind",
     ("#7a3a25", "#c8603a", "#a98863", "#cf9d62", "#ffa060", "#ffe0c0"),
     "Wild Draw|Double Nock|Quiver Dance|Backhand Arrow|Hunter's Turn|Long Draw|Seam Piercer|Heavy Fletch|Duel Shot|Shenting Challenge|Stag Leap|Dive Volley|Swerve Step|Arrow Gale|Hundred Feathers"),
    ("gan_ning", "Gan Ning", "甘寧", "Xingba", "wu", "m",
     "The Bell Pirate",
     "Gan Ning led a gang of river riders in Ba Commandery, known for the bells he wore, before he served Liu Biao, Huang Zu, and finally Sun Quan. He rose fast in Wu. In 213 he led one hundred men on a night raid against Cao Cao's camp at Ruxu.",
     ("Listen for the bells, and then pray!", "A hundred men, a dark night, a camp in flames!", "Tell my men the bell is silent. They will know."),
     (102, 1.15, 0.9, 7.4, 1.0), 3, 1.0, "dual", "water",
     ("#a0352b", "#1e4f6b", "#b98e63", "#d1a468", "#4fc3ff", "#d8f4ff"),
     "Bell Chime|Hook Drag|Anchor Flip|Tide Slash|Pirate's Cut|Brine Hook|Rope Swing|Cutlass Spin|Plank Walk|Raider's Roar|Mast Climb|Splash Drop|Wake Dash|Whirlpool|Hundred Night Raiders"),
    ("huang_gai", "Huang Gai", "黃蓋", "Gongfu", "wu", "m",
     "Veteran of Three Lords",
     "Huang Gai followed Sun Jian, Sun Ce, and Sun Quan in turn and was known as a scarred, steady veteran. At Red Cliffs in 208 he sent Cao Cao a false letter of surrender, then brought fire ships against the chained fleet. He later governed districts of Wu.",
     ("Scars are just orders that I obeyed.", "A burnt fleet is the best letter I ever wrote.", "I served three lords. I have no more to give."),
     (128, 1.15, 1.2, 5.9, 1.0), 2, 1.06, "one", "fire",
     ("#6e2a22", "#9a5a30", "#a07f5a", "#c49a5c", "#ff5a1e", "#ffc07a"),
     "Iron Lash|Old Crack|Bitter Welt|Veteran's Rod|Dock Snap|Mast Splitter|Hull Breaker|Anvil Drop|Scarred Knot|Three Lords' Debt|Deck Hop|Ram Plunge|Fireship Run|Burning Coil|Torch Fleet"),
    ("lu_xun", "Lu Xun", "陸遜", "Boyan", "wu", "m",
     "Scholar of Yiling",
     "Lu Xun began as a young scholar-official of a great family of Wu Commandery, and Lu Meng recommended him for command at Jing. In 219 he helped take Jing Province. In 222 he held back at Yiling until Liu Bei's camps grew dry and tired, then burned them.",
     ("A cautious step is not a coward's step.", "Let them burn out their own anger.", "Tell the lord I kept the camp in order."),
     (92, 0.95, 0.95, 6.8, 1.3), 4, 1.0, "one", "wind",
     ("#b04a3a", "#2c3a4a", "#bd9a76", "#dcb47e", "#ff9f68", "#ffe9d2"),
     "Brush Stroke|Scholar's Parry|Quiet Edge|Patient Hand|Linked Lines|Weigh Cut|Slow Tide|Mountain Wait|Spark of Dusk|Tinder Sweep|Swallow Dip|Gorge Fall|Withdrawn Step|Creeping Flame|Seven Hundred Li"),
    ("sun_shangxiang", "Sun Shangxiang", "孫尚香", "", "wu", "f",
     "Armed Princess of Wu, Bride of Liu Bei",
     "Sun Shangxiang, sister of Sun Quan, was known for her fierce spirit and a guard of maids who carried swords. In 209 she wed Liu Bei to seal the alliance. Around 211 she sailed home to Wu with Liu Shan, until Zhao Yun and Zhang Fei stopped the boat.",
     ("Do not call me a lady. Call me captain.", "Ha! Brother, did you see that?", "Tell my husband I fought well."),
     (94, 1.0, 0.9, 7.2, 1.2), 3, 0.94, "one", "none",
     ("#c9473a", "#e5a25a", "#c79f78", "#eab86e", "#ff8f6a", "#ffe0d0"),
     "Bangle Flick|Sharp Retort|Lunge and Cut|Skirt Spin|Quick Riposte|Courtyard Slash|Maiden Rally|Banner Whirl|Horse Vault|Blade Parade|Sparrow Vault|Hawk Stoop|Chase Down|Steel Pirouette|Two Houses' Bride"),
    ("da_qiao", "Da Qiao", "大喬", "", "wu", "f",
     "The Elder Qiao Sister",
     "Da Qiao was the elder of the two Qiao sisters of Wan, famed as great beauties of Jiangdong. When Sun Ce took Wan in 199, he took her as his wife. After he died in 200 she lived on in Wu as a widow.",
     ("Peace is worth more than any victory.", "May rain and spring return to this land.", "Carry my husband's dream for me."),
     (82, 0.8, 0.85, 6.5, 1.3), 4, 0.93, "caster", "water",
     ("#c85a5a", "#8a3a3a", "#d1a98a", "#e6c08a", "#8ad8ff", "#f0fbff"),
     "Dew Drop|Lotus Parry|Spring Ripple|Petal Press|Willow Sway|Brook Pulse|Parasol Spin|Mirror Pool|Mourning Rain|Peony Crash|Leaf Float|Pond Drop|Lily Glide|Flowing Veil|Rain on Jiangdong"),
    ("xiao_qiao", "Xiao Qiao", "小喬", "", "wu", "f",
     "The Younger Qiao Sister",
     "Xiao Qiao was the younger of the Qiao sisters and the wife of Zhou Yu, who wed her as Sun Ce wed Da Qiao. The novel claims Cao Cao hoped to keep the sisters in his Bronze Sparrow Tower, which fires Zhou Yu to fight. She bore him two sons and a daughter.",
     ("A fan can hide a smile, and a blade.", "Gongjin, look! The flames made a rainbow.", "Sing for me when the fire is out."),
     (84, 0.85, 0.85, 7.1, 1.3), 4, 0.91, "fan", "light",
     ("#d86a6a", "#a84a4a", "#d8b090", "#efca94", "#ffb0c8", "#fff0f6"),
     "Silk Flutter|Red Flick|Twin Sweep|Blossom Rush|Ribbon Toss|Cherry Gust|Warm Breeze|Fan Barrage|Lantern Whirl|Crimson Waltz|Spring Hop|Petal Descent|Sprite Dash|Fluttering Court|Phoenix Fan Dance"),

    # ---------------------------------------------------------------- OTHER
    ("lu_bu", "Lu Bu", "呂布", "Fengxian", "other", "m",
     "The Flying General",
     "Lu Bu of Wuyuan was called the finest fighter of his age and rode the horse Red Hare with a halberd in hand. He killed his foster father Ding Yuan for Dong Zhuo, then killed Dong Zhuo for Wang Yun in 192. Over the next years he seized Yan and Xu, lost them, and trusted no one while few trusted him. At Xiapi in 198 his own officers bound him, and Cao Cao had him put to death.",
     ("Who among you can stand before me?", "Of course I won. Was there doubt?", "Betrayed again... then I was right to trust no one."),
     (140, 1.3, 1.0, 7.0, 1.2), 5, 1.15, "two", "dark",
     ("#2a1a22", "#a01c2a", "#888e98", "#b8903a", "#ff3a4a", "#ffc0c8"),
     "Peak Thrust|Flying Cut|Fang Rake|Twin Moon|Rampage Step|Sky Ripper|Warlord's Crush|Gate Hammer|Peerless Wheel|Betrayer's Edge|Stork Leap|Meteor Fall|Hare Stampede|Scarlet Cyclone|Ten Thousand Fall"),
    ("dong_zhuo", "Dong Zhuo", "董卓", "Zhongying", "other", "m",
     "The Tyrant of Luoyang",
     "Dong Zhuo, a warlord from Longxi, marched on Luoyang in 189 and set the child Emperor Xian on the throne. In 190 he burned the looted capital and moved the court to Chang'an. His own guard Lu Bu killed him in 192, and crowds are said to have cheered.",
     ("The empire is mine! Bring wine and meat!", "Kneel before the court, or burn with it.", "Fengxian... my own son... you?"),
     (138, 1.2, 1.25, 5.8, 0.9), 3, 1.12, "two", "fire",
     ("#3a2a3a", "#6a2f58", "#7c7480", "#a8803c", "#b24cff", "#ead0ff"),
     "Gluttonous Swing|Feast Chop|Tyrant's Heave|Table Flip|Palace Crusher|Heavy Tax|Cruel Wheel|Ruinous Cleave|Ashen Crown|Bloated Rage|Belly Drop|Roof Collapse|Looter's Rush|Burning Luoyang|Tyrant's Court"),
    ("zhang_jiao", "Zhang Jiao", "張角", "", "other", "m",
     "General of Heaven",
     "Zhang Jiao founded the Way of Great Peace and healed the poor with charmed water, drawing hundreds of thousands to his side. In 184 his followers rose in yellow headcloths across the empire. He died of illness that year, and Huangfu Song crushed the movement.",
     ("The yellow sky rises! The blue sky is dead!", "The Way of Great Peace shall not be hidden.", "I fall, but the yellow cloth will outlive me."),
     (88, 0.9, 0.85, 6.2, 1.4), 4, 1.0, "caster", "lightning",
     ("#d4b23a", "#7a5a1c", "#c4b88a", "#8a6a22", "#ffe24a", "#fff7c2"),
     "Yellow Talisman|Holy Water|Charm Strip|Sky Tally|Chanted Spark|Peace Staff|Heaven's Gourd|Rite of Rain|Sealed Sigil|Nine Rings Fall|Floating Charm|Thunder Drop|Incense Dash|Blessing Storm|Yellow Heaven Rises"),
    ("yuan_shao", "Yuan Shao", "袁紹", "Benchu", "other", "m",
     "Lord of Four Provinces",
     "Yuan Shao came from a house that held the highest offices for four generations and led the coalition against Dong Zhuo in 190. He took four northern provinces and fielded the largest army of the north. In 200 he lost at Guandu and died in 202.",
     ("Four generations of dukes stand behind me.", "Of course. My blood was meant to win.", "If only I had listened to Tian Feng."),
     (116, 1.05, 1.1, 6.2, 1.0), 2, 1.03, "one", "none",
     ("#7a3f6a", "#c9a24a", "#b0a8b8", "#d9b85a", "#e08aff", "#f6dcff"),
     "Four Dukes' Cut|Banner Cut|Grand Gesture|Hesitant Slash|Noble Edge|Heavy Standard|Host Crush|Wide Levy|Jade Command|Ten Thousand Bows|Proud Vault|Heir's Plunge|Cavalry Wedge|Endless Ranks|Hundred Thousand Strong"),
    ("hua_xiong", "Hua Xiong", "華雄", "", "other", "m",
     "Guardian of Sishui Gate",
     "Hua Xiong was a fierce general under Dong Zhuo who held Sishui Gate against the coalition in 190. The histories credit Sun Jian with beating him. The novel instead has him cut down by Guan Yu before a cup of warmed wine went cold.",
     ("I guard this gate. Send me anyone.", "Who else wants a taste of this pass?", "The wine... is still warm..."),
     (124, 1.2, 1.1, 6.0, 0.95), 2, 1.1, "two", "none",
     ("#3d3d3d", "#5a2a2a", "#868686", "#9a7a3a", "#ff9a4a", "#ffe0b0"),
     "Pass Guard|Arrogant Slash|Heavy Saber|Warm Welcome|Rough Roll|Western Cleave|Stout Swing|Gate Crusher|Pike Breaker|Sishui Hammer|Mount Pounce|Tower Fall|Charging Guard|Bladed Gale|Vanguard's Pride"),
    ("yan_liang", "Yan Liang", "顏良", "", "other", "m",
     "Vanguard of Hebei",
     "Yan Liang was a general under Yuan Shao, known for rash courage. In 200 he led the vanguard that besieged Baima against Cao Cao's forces. Guan Yu rode straight at his banner and cut him down before the whole army, which shook Yuan Shao's camp.",
     ("I ride for Lord Yuan!", "Hebei's lances break everything!", "Who was that red-faced rider?"),
     (120, 1.2, 1.0, 6.4, 1.0), 3, 1.08, "two", "none",
     ("#4f5f6a", "#8a3a3a", "#98a2aa", "#b69a54", "#ff6a6a", "#ffd6d6"),
     "Boma Charge|Northern Thrust|Hebei Spear|Proud Lance|Reckless Jab|Heavy Haft|Ranks Cutter|Pennant Pin|Lance Whip|Bold Gallop|Rear Guard Hop|Vanguard Drop|Ram Dash|Wild Pike|Last Charge"),
]

# ---------------------------------------------------------------------------
# WEAPONS  id -> dict
#  tiers: four names; skills: tier 1..3 skills; length; lore; type
# ---------------------------------------------------------------------------
GRIP = {"one": "one", "two": "two", "dual": "dual", "bow": "bow", "fist": "fist", "fan": "fan", "caster": "staff"}

WEAPONS = {
    "zhao_yun": dict(
        name="Dragon-Gall Spear", name_cn="龍膽銀槍", type="spear", length=1.9,
        lore="A plain silver-headed spear, light enough for one hand and quick enough to turn a rider's blade. Tradition says it never left its owner's side from Changshan to his last campaign.",
        tiers=["Soldier's Spear", "Silver Changshan Spear", "Dragon-Gall Spear", "Radiant Dragonheart Changshan Lance"],
        skills=["attack_speed", "range", "wave_on_h4"]),
    "guan_yu": dict(
        name="Green Dragon Crescent Blade", name_cn="青龍偃月刀", type="crescent_blade", length=2.3,
        lore="A long pole topped with a crescent blade that weighs eighty-two jin in the novel. Few men can lift it, and fewer can swing it from a galloping horse.",
        tiers=["Plain Crescent Blade", "Moonwater Crescent", "Green Dragon Crescent", "Emerald Dragon Moonlit-Crescent Blade"],
        skills=["critical_ko", "guard_break", "wave_on_h4"]),
    "zhang_fei": dict(
        name="Eight-Foot Serpent Spear", name_cn="丈八蛇矛", type="spear", length=2.4,
        lore="A spear eight feet long whose blade bends like a snake, and so it is named for one. Its owner liked to charge first and shout his name afterwards.",
        tiers=["Iron Pike", "Coiled Serpent Spear", "Eight-Foot Serpent Spear", "Thunder-Roar Serpent Lance"],
        skills=["guard_break", "armor", "critical_ko"]),
    "zhuge_liang": dict(
        name="Crane Feather Fan", name_cn="鶴羽扇", type="fan", length=0.7,
        lore="A fan of white crane feathers that its owner waved to mark the change of a plan. In his hand it signals wind, fire, and the next move of a whole army.",
        tiers=["Plain Feather Fan", "White Crane Fan", "Eight Winds Fan", "East Wind Fan"],
        skills=["range", "musou_gain", "wind"]),
    "ma_chao": dict(
        name="Tiger-Head Spear", name_cn="虎頭長槍", type="spear", length=2.2,
        lore="A long cavalry lance with a gilded tiger-head collar, made for the open grass of the west. It is balanced to hit hardest at full gallop.",
        tiers=["Cavalry Lance", "Xiliang Lance", "Tiger-Head Spear", "Silver Tiger Thunder Lance"],
        skills=["attack_speed", "critical_ko", "ice"]),
    "huang_zhong": dict(
        name="Ironwood Great Bow", name_cn="鐵胎大弓", type="bow", length=1.6,
        lore="A heavy bow of iron-cored wood that few younger men could draw to the ear. Its owner never missed at a hundred paces, even with gray in his beard.",
        tiers=["Hunter's Bow", "Ironwood Bow", "Dingjun Longbow", "Bow of Unfaded Years"],
        skills=["range", "critical_ko", "fire"]),
    "liu_bei": dict(
        name="Paired Swords of Han", name_cn="雌雄雙劍", type="twin_swords", length=1.0,
        lore="A matched pair of swords, one long and one short, forged to be used together. Their owner carried them as a sign that he would fight for his people and never against them.",
        tiers=["Plain Twin Swords", "Peach Garden Pair", "Paired Swords of Han", "Twin Swords of Benevolence"],
        skills=["heal_on_ko", "armor", "musou_gain"]),
    "huang_yueying": dict(
        name="Clockwork Repeater", name_cn="連弩", type="crossbow", length=0.9,
        lore="A repeating crossbow with a brass cog that feeds a bolt each time the lever is pulled. It comes from tales of her workshop, where machines walked and arrows flew in rows.",
        tiers=["Wooden Repeater", "Brass Repeater", "Clockwork Crossbow", "Grand Repeating Crossbow"],
        skills=["attack_speed", "range", "lightning"]),
    "zhurong": dict(
        name="Fire-God Knives", name_cn="火神飛刀", type="throwing_knives", length=0.7,
        lore="A set of balanced throwing knives, each marked with the sign of the fire god. A sure arm can keep four of them in the air at once.",
        tiers=["Hearth Knives", "Cinder Knives", "Ember Throwing Knives", "Zhurong's Ancestral Fire Knives"],
        skills=["fire", "critical_ko", "wave_on_h4"]),
    "meng_huo": dict(
        name="Boar-Tusk Gauntlets", name_cn="獠牙鐵拳", type="fist", length=0.6,
        lore="A pair of iron gauntlets studded with boar tusks, made for a king who prefers a brawl to a duel. The weight alone can crack a shield.",
        tiers=["Bone Knuckles", "Tusk Knuckles", "Boar-Tusk Gauntlets", "Nanman King's Bone Gauntlets"],
        skills=["armor", "poison", "lifesteal"]),
    "cao_cao": dict(
        name="Yitian Sword", name_cn="倚天劍", type="sword", length=1.1,
        lore="A sword said to cut iron as if it were cloth, kept by a ruler who trusted no one fully. Its name means leaning on heaven, which was meant as a boast.",
        tiers=["Officer's Sword", "Qinggang Sword", "Yitian Sword", "Imperial Yitian Sword"],
        skills=["lifesteal", "musou_gain", "lightning"]),
    "xiahou_dun": dict(
        name="Hard Edge Saber", name_cn="剛烈刀", type="blade", length=1.2,
        lore="A broad single-edged saber with a thick back and a short grip, built for chopping at close range. Its owner lost an eye but never his temper.",
        tiers=["Plain Saber", "Northern Saber", "Hard Edge Saber", "Unflinching One-Eye Saber"],
        skills=["lifesteal", "armor", "critical_ko"]),
    "zhang_liao": dict(
        name="Wind-Fang Halberd", name_cn="風牙戟", type="halberd", length=2.1,
        lore="A light halberd with a narrow crescent, built for riding through lines rather than standing in them. Its owner used it to cross a river through an army.",
        tiers=["Cavalry Halberd", "Xiaoyao Halberd", "Wind-Fang Halberd", "Narrow-Ford Wind Halberd"],
        skills=["attack_speed", "critical_ko", "wind"]),
    "xu_chu": dict(
        name="Tiger-Head Great Blade", name_cn="虎頭大刀", type="blade", length=1.8,
        lore="A great blade as heavy as an ox yoke, with a hammer head on its back. Only a man who could drag a bull by the tail would call it handy.",
        tiers=["Woodcutter's Blade", "Heavy Ox Blade", "Tiger-Head Great Blade", "Tiger Fool's Mountain Blade"],
        skills=["guard_break", "armor", "critical_ko"]),
    "dian_wei": dict(
        name="Twin Gate Halberds", name_cn="雙鐵戟", type="twin_halberds", length=1.0,
        lore="Two short halberds, each forged from a single bar, that an ordinary man would need both hands to swing. Together they once held a gate for a whole night.",
        tiers=["Gate-Post Halberds", "Iron Hinge Halberds", "Twin Wancheng Halberds", "Last Gate Twin Halberds"],
        skills=["armor", "guard_break", "heal_on_ko"]),
    "xu_huang": dict(
        name="Hedong Great Axe", name_cn="河東大斧", type="axe", length=1.7,
        lore="A broad axe with a head as wide as a plate, made in the smithies of Hedong. It is meant to cut down banners, chests, and wagon wheels.",
        tiers=["Wood Axe", "Hedong Axe", "Hedong Great Axe", "Grain-Burner's War Axe"],
        skills=["guard_break", "critical_ko", "fire"]),
    "cao_ren": dict(
        name="Bulwark Sword", name_cn="護城劍", type="sword", length=1.0,
        lore="A straight sword paired with a round bronze guard, built for the man who stands in front. It is the weapon of someone who holds walls rather than takes them.",
        tiers=["Rampart Blade", "Garrison Sword", "Bulwark Sword", "Golden Lock Bulwark"],
        skills=["armor", "guard_break", "heal_on_ko"]),
    "sima_yi": dict(
        name="Dusk Hawk Staff", name_cn="暮鷹杖", type="staff", length=1.6,
        lore="A dark wooden staff capped with the head of a hawk, carried by a man who rarely showed his strength in public. It points where the enemy will be, not where he is.",
        tiers=["Scholar's Cane", "Hawk-Head Staff", "Dusk Staff", "Staff of Patient Shadows"],
        skills=["musou_gain", "lifesteal", "range"]),
    "zhen_ji": dict(
        name="Luo River Flute", name_cn="洛水玉簫", type="flute", length=0.8,
        lore="A flute of white jade cut from a single stem and tied with a blue silk cord. People say its low note chills the water of the Luo.",
        tiers=["Bamboo Flute", "Jade Flute", "Luo River Flute", "Moonlit Luo Jade Flute"],
        skills=["ice", "musou_gain", "heal_on_ko"]),
    "cai_wenji": dict(
        name="Burnt-Tail Zither", name_cn="焦尾琴", type="zither", length=1.0,
        lore="A zither whose wood was pulled half-burned from a fire and still sings with a deep, clear tone. Its owner said music was the one home that raiders could not take.",
        tiers=["Wooden Zither", "Silk-String Zither", "Burnt-Tail Zither", "Eighteen Songs Zither"],
        skills=["heal_on_ko", "musou_gain", "wave_on_h4"]),
    "sun_ce": dict(
        name="Tiger Cub Saber", name_cn="虎子刀", type="blade", length=1.5,
        lore="A heavy saber with a curved tip, carried by a young leader who liked to fight in front. It cuts hard, and its owner never looks back to see who follows.",
        tiers=["Young Tiger Saber", "Jiangdong Saber", "Tiger Cub Saber", "Conqueror's Dawn Saber"],
        skills=["attack_speed", "critical_ko", "wave_on_h4"]),
    "zhou_yu": dict(
        name="Lyre Sword", name_cn="琴劍", type="sword", length=1.1,
        lore="A slender sword with a bright blade and a hilt carved like a lyre. Its owner loved music and fire in about equal parts.",
        tiers=["Music Master's Sword", "Lyre Sword", "Crimson Lyre Sword", "Phoenix Lyre Sword"],
        skills=["fire", "musou_gain", "wave_on_h4"]),
    "sun_quan": dict(
        name="Jiangdong Longsword", name_cn="江東長劍", type="sword", length=1.2,
        lore="A long sword with a jade-green hilt, kept by a ruler who learned to wait. It is cut for dignity first and for killing only after that.",
        tiers=["Court Sword", "Mooring Sword", "Jiangdong Longsword", "Imperial Wu Longsword"],
        skills=["armor", "musou_gain", "heal_on_ko"]),
    "taishi_ci": dict(
        name="Donglai Longbow", name_cn="東萊長弓", type="bow", length=1.7,
        lore="A tall longbow strung with twisted sinew, strong enough to pin a rider's banner to a post. Its owner could shoot with either hand.",
        tiers=["Donglai Hunting Bow", "Donglai Longbow", "Shenting Longbow", "Hundred Feathers Longbow"],
        skills=["range", "attack_speed", "critical_ko"]),
    "gan_ning": dict(
        name="Bell Hook Swords", name_cn="鈴鉤雙刀", type="hook_swords", length=0.9,
        lore="Two curved hook swords with bells on the guards, so that his men always know where he fights. The bells are a challenge to every enemy who hears them.",
        tiers=["River Hooks", "Bell Hook Swords", "Brine Bell Hooks", "Hundred Raiders Bell Hooks"],
        skills=["attack_speed", "lifesteal", "critical_ko"]),
    "huang_gai": dict(
        name="Iron Whip", name_cn="鐵鞭", type="whip", length=1.3,
        lore="A four-sided iron whip as thick as a wrist, plain and heavy. It dents armor rather than cutting it, and it leaves no wound that can be hidden.",
        tiers=["Rusted Iron Whip", "Iron Whip", "Three Lords' Iron Whip", "Fireship Iron Whip"],
        skills=["guard_break", "fire", "armor"]),
    "lu_xun": dict(
        name="Ink-Edge Sword", name_cn="墨鋒劍", type="sword", length=1.1,
        lore="A narrow sword in a black lacquered scabbard, owned by a man who avoided drawing it. When it leaves the sheath the fight is usually decided already.",
        tiers=["Scholar's Sword", "Ink-Edge Sword", "Quiet Edge Sword", "Sword of Patient Fire"],
        skills=["attack_speed", "wind", "musou_gain"]),
    "sun_shangxiang": dict(
        name="Bridal Rapier", name_cn="新婚細劍", type="rapier", length=1.0,
        lore="A slim rapier given to the sister of Sun Quan by the family armorer, who made it for a bride who would not stay at home. It is light, fast, and sharper than any court ornament. Its owner carried it into her brother's halls and into her husband's camps with equal ease.",
        tiers=["Maiden Rapier", "Bridal Rapier", "Rapier of Two Houses", "Two Houses Bridal Rapier"],
        skills=["attack_speed", "critical_ko", "wind"]),
    "da_qiao": dict(
        name="Dewdrop Parasol", name_cn="露珠傘", type="parasol", length=1.1,
        lore="A silk parasol whose ribs are sharpened bronze, carried by a lady of Wan. It turns rain, sunlight, and the occasional blade.",
        tiers=["Paper Parasol", "Dewdrop Parasol", "Peony Parasol", "Parasol of Spring Rain"],
        skills=["heal_on_ko", "musou_gain", "range"]),
    "xiao_qiao": dict(
        name="Crimson Silk Fans", name_cn="絳絹扇", type="fan", length=0.65,
        lore="A pair of silk fans painted with cherry blossoms and edged with thin steel along the ribs. They flutter like wings and cut like razors.",
        tiers=["Silk Fans", "Cherry Silk Fans", "Crimson Silk Fans", "Phoenix Silk Fans"],
        skills=["attack_speed", "musou_gain", "wind"]),
    "lu_bu": dict(
        name="Heaven-Square Halberd", name_cn="方天畫戟", type="halberd", length=2.3,
        lore="A halberd with a crescent blade on one side and a spear point on top, painted with red lacquer. It is said that no other man could swing it from horseback for a full day.",
        tiers=["Painted Halberd", "Fangtian Halberd", "Red Hare Halberd", "Heaven-Square Painted Halberd"],
        skills=["critical_ko", "attack_speed", "wave_on_h4"]),
    "dong_zhuo": dict(
        name="Tyrant's Cleaver", name_cn="暴君斬刀", type="cleaver", length=1.6,
        lore="A broad cleaver made for butchering oxen, taken up by a warlord who never lost his taste for meat. It is heavy and brutal, and more feared than any fine sword.",
        tiers=["Butcher's Cleaver", "Heavy Cleaver", "Tyrant's Cleaver", "Ruinous Court Cleaver"],
        skills=["lifesteal", "armor", "guard_break"]),
    "zhang_jiao": dict(
        name="Nine-Ring Staff", name_cn="九環杖", type="staff", length=1.7,
        lore="A staff of nine rings that clinks as its owner walks, said to carry the voice of the Way of Great Peace. The talismans tied to its head are painted in yellow.",
        tiers=["Peasant Staff", "Nine-Ring Staff", "Talisman Staff", "Staff of Yellow Heaven"],
        skills=["lightning", "musou_gain", "wave_on_h4"]),
    "yuan_shao": dict(
        name="Four Dukes Blade", name_cn="四世三公劍", type="sword", length=1.2,
        lore="A bright sword with a gold inlaid hilt, passed down through four generations of ministers. It is more a badge of birth than a tool, though it cuts well enough.",
        tiers=["Lord's Sword", "Noble Blade", "Four Dukes Blade", "Sword of Four Provinces"],
        skills=["armor", "range", "musou_gain"]),
    "hua_xiong": dict(
        name="Pass Guard Saber", name_cn="守關刀", type="blade", length=1.7,
        lore="A long saber made for guarding a pass, with a hooked back to pull riders from their saddles. It is wide at the tip and quick for its weight.",
        tiers=["Gate Saber", "Sishui Saber", "Pass Guard Saber", "Vanguard Pass Saber"],
        skills=["guard_break", "critical_ko", "armor"]),
    "yan_liang": dict(
        name="Hebei Lance", name_cn="河北長槍", type="spear", length=2.2,
        lore="A long iron-headed lance from the plains of Hebei, thick in the shaft and easy to carry on a charge. It suits a man who rides straight for the enemy banner.",
        tiers=["Hebei Spear", "Heavy Hebei Lance", "Boma Lance", "Vanguard's Fury Lance"],
        skills=["range", "critical_ko", "guard_break"]),
}

# ---------------------------------------------------------------------------
# CAMPAIGNS
# ---------------------------------------------------------------------------
def obj(i, text, typ, main, target, count=0, time=0):
    return {"id": "o%d" % i, "text": text, "type": typ, "main": main, "target": target, "count": count, "time": time}


CAMPAIGNS = {
    "yellow_turban": dict(
        title="The Yellow Turban Rebellion", title_cn="黃巾之亂", year=184,
        place="Yingchuan and Guangzong", kingdom="wei", default_heroes=["cao_cao"],
        intro=[
            "In the year Jiazi, 184, the preacher Zhang Jiao raised the Yellow Turbans across the empire. Hundreds of thousands of hungry farmers tied yellow cloth about their heads and rose against the Han.",
            "The court sent Huangfu Song, Zhu Jun, and Lu Zhi against them. Among the officers who rode out was a young cavalry captain named Cao Cao, who first won fame fighting the rebels in Yingchuan.",
            "Now the rebel host is driven back into the marsh country near Guangzong. Break its lines, take the camp where Zhang Jiao's brothers hold command, and end the rising before the winter floods.",
        ],
        outro_win=[
            "The rebel host breaks and scatters. Zhang Jiao dies of illness at Guangzong, and Huangfu Song opens his coffin to show the head. The war is won, but the hunger that fed it remains in the land.",
            "Cao Cao is rewarded for his service. He has seen how weak the Han army has grown, and he does not forget it.",
        ],
        outro_lose=["Your line breaks in the marsh and the rebels pour across the plain. The court sends fresh troops, but the rising spreads for another year."],
        objectives=[
            obj(1, "Take the rebel command camp", "capture", True, "rebel_command_camp"),
            obj(2, "Defeat the rebel leader Zhang Bao", "defeat", True, "zhang_bao"),
            obj(3, "Defeat 300 rebels", "kos", False, "", count=300),
            obj(4, "Hold the Han supply camp", "defend_base", False, "han_supply_camp"),
        ],
        rewards=dict(gold=500, xp=300, unlock_heroes=["liu_bei", "zhang_fei"], unlock_campaigns=["hulao_gate"]),
        par=dict(time=480, kos=300),
        map=dict(theme="marsh", size=[200, 160], seed=184, time="dusk", weather="rain", music="battle_01"),
    ),
    "hulao_gate": dict(
        title="The Siege of Hulao Gate", title_cn="虎牢關之戰", year=190,
        place="Hulao Pass, Xingyang", kingdom="shu", default_heroes=["guan_yu", "zhang_fei", "liu_bei"],
        intro=[
            "In 190 the warlords of the east joined to destroy Dong Zhuo, who held the child emperor in Luoyang. Yuan Shao led the coalition, and its army gathered along the Yellow River.",
            "Dong Zhuo burned Luoyang and moved the court west, but he left strong guards at the pass of Hulao, the key to the old capital. Hua Xiong and then Lu Bu rode out to meet every challenger.",
            "Liu Bei and his two sworn brothers hold no great rank here, only courage. Break the gate defenders, face Lu Bu in the field, and open the road to Luoyang.",
        ],
        outro_win=[
            "Lu Bu falls back behind the walls, and the gate is open. The coalition cheers, yet its leaders still wait for each other to move first.",
            "The three brothers leave with a name that every camp now speaks.",
        ],
        outro_lose=["The brothers fall back from the gate, and Lu Bu's riders cut down the stragglers. The coalition loses heart and begins to break apart."],
        objectives=[
            obj(1, "Defeat Hua Xiong at the gate", "defeat", True, "hua_xiong"),
            obj(2, "Defeat Lu Bu in the field", "defeat", True, "lu_bu"),
            obj(3, "Capture the gate towers", "capture", False, "gate_towers"),
            obj(4, "Defeat 250 soldiers", "kos", False, "", count=250),
        ],
        rewards=dict(gold=650, xp=400, unlock_heroes=["zhang_liao", "dian_wei"], unlock_campaigns=["guandu"]),
        par=dict(time=540, kos=320),
        map=dict(theme="fortress", size=[220, 170], seed=190, time="dawn", weather="clear", music="battle_02"),
    ),
    "guandu": dict(
        title="The Battle of Guandu", title_cn="官渡之戰", year=200,
        place="Guandu, on the Yellow River", kingdom="wei", default_heroes=["cao_cao", "xiahou_dun"],
        intro=[
            "In 200 Yuan Shao marched south from Hebei with an army many times larger than Cao Cao's. Cao Cao dug in at Guandu, near the Yellow River, and held the line for months as his grain ran short.",
            "Yuan Shao's men built earth mounds and towers that rained arrows into the camp. Cao Cao answered with stone throwers and a patient defense, and he waited for one side to break.",
            "Then Xu You, a defector from Yuan's camp, revealed where the great army stored its grain at Wuchao. Ride by night with five thousand picked men, burn the stores, and the host will starve.",
        ],
        outro_win=[
            "The Wuchao granaries burn, and Yuan Shao's host breaks apart at dawn. In the years that follow, Cao Cao takes the whole of the north.",
            "Letters from his own officers to Yuan Shao are found in the captured camp, and Cao Cao burns them unread.",
        ],
        outro_lose=["The night raid fails and the granaries stay whole. Yuan Shao's great army pushes on, and Cao Cao's thin line gives way."],
        objectives=[
            obj(1, "Capture the Wuchao granary", "capture", True, "wuchao_granary"),
            obj(2, "Defeat Chunyu Qiong, guard of Wuchao", "defeat", True, "chunyu_qiong"),
            obj(3, "Hold the main camp at Guandu", "defend_base", False, "main_camp"),
            obj(4, "Defeat 400 soldiers", "kos", False, "", count=400),
        ],
        rewards=dict(gold=800, xp=520, unlock_heroes=["xu_chu", "xu_huang", "cao_ren"], unlock_campaigns=["changban"]),
        par=dict(time=600, kos=420),
        map=dict(theme="autumn_plateau", size=[240, 180], seed=200, time="dusk", weather="leaves", music="battle_03"),
    ),
    "changban": dict(
        title="The Battle of Changban", title_cn="長坂之戰", year=208,
        place="Changban Slope, Dangyang", kingdom="shu", default_heroes=["zhao_yun", "zhang_fei"],
        intro=[
            "In the autumn of 208 Liu Biao died, and his son handed Jing Province to Cao Cao. Liu Bei fled south with his officers and a vast crowd of civilians who refused to be left behind.",
            "Cao Cao sent his fastest riders after them and caught the column at Changban. In the chaos Liu Bei's wife and infant son were left behind, and the line of refugees was cut apart.",
            "Zhao Yun turns back alone to search for the family, and Zhang Fei prepares to hold the bridge at Dangyang. Gain time and bring the young heir home.",
        ],
        outro_win=[
            "Zhao Yun carries the infant Liu Shan out of the lines, and Zhang Fei's roar stops the pursuit at the bridge. Liu Bei crosses the river to join Guan Yu's boats.",
            "Cao Cao's army pays for its haste, and the road to Jiangxia lies open.",
        ],
        outro_lose=["The column is scattered and Liu Bei's family is lost in the dust. Cao Cao's riders reach the river before the boats do."],
        objectives=[
            obj(1, "Find the young heir and bring him out", "escort", True, "liu_shan"),
            obj(2, "Hold the bridge at Dangyang", "defend_base", True, "dangyang_bridge"),
            obj(3, "Defeat the pursuit leader Cao Chun", "defeat", False, "cao_chun"),
            obj(4, "Keep the refugees alive until the boats leave", "protect", False, "refugees", time=420),
        ],
        rewards=dict(gold=900, xp=650, unlock_heroes=["zhuge_liang", "huang_yueying", "huang_zhong"], unlock_campaigns=["red_cliffs"]),
        par=dict(time=600, kos=380),
        map=dict(theme="plains", size=[260, 180], seed=208, time="dusk", weather="clear", music="battle_04"),
    ),
    "red_cliffs": dict(
        title="The Night Fire at the Red Cliffs", title_cn="赤壁之戰", year=208,
        place="Red Cliffs, on the Yangtze", kingdom="wu", default_heroes=["zhou_yu", "zhuge_liang"],
        intro=[
            "In the winter of 208 Cao Cao came down the Yangtze with a fleet taken from Jing Province and an army that claimed eight hundred thousand men. Sun Quan's court split between those who urged surrender and those who urged war.",
            "Zhou Yu stood for war, and Zhuge Liang came from Liu Bei to join the alliance. Cao Cao's northern soldiers suffered from seasickness, so he chained his ships together to steady them.",
            "On a night with a strong wind, Huang Gai's fire ships sail toward the chained fleet under a flag of surrender. Light the river, break the fleet, and hold the shore against the retreat.",
        ],
        outro_win=[
            "The fleet burns from end to end, and Cao Cao's army flees north through the marshes of Huarong. The south is saved for a generation.",
            "Zhou Yu and Liu Bei's forces press on to Jiangling, but the alliance already shows its first cracks.",
        ],
        outro_lose=["The fire ships are stopped short, and the chained fleet stands unbroken. The south has no army left to hold the river."],
        objectives=[
            obj(1, "Set fire to the chained fleet", "capture", True, "chained_fleet"),
            obj(2, "Defeat the northern fleet commander", "defeat", True, "cao_admiral"),
            obj(3, "Protect Huang Gai's fire ships", "protect", False, "fire_ships"),
            obj(4, "Defeat 450 soldiers", "kos", False, "", count=450),
        ],
        rewards=dict(gold=1000, xp=800, unlock_heroes=["sun_quan", "huang_gai", "gan_ning"], unlock_campaigns=["tong_gate"]),
        par=dict(time=660, kos=450),
        map=dict(theme="river_night", size=[260, 200], seed=2081, time="night", weather="embers", music="battle_05"),
    ),
    "tong_gate": dict(
        title="The Battle of Tong Gate", title_cn="潼關之戰", year=211,
        place="Tong Pass and the Wei River", kingdom="wei", default_heroes=["cao_cao", "xu_chu", "xu_huang"],
        intro=[
            "In 211 Cao Cao marched west against the Liang warlords Ma Chao and Han Sui, who held the pass of Tong. The pass guards the road between the Yellow River and the mountains, and every army must cross it to enter Guanzhong.",
            "Ma Chao's cavalry struck the crossing of the Wei River while Cao Cao's army was still on the near bank. Cao Cao was nearly captured, and Xu Chu carried him to a boat under a rain of arrows.",
            "Xu Huang has already taken the far bank by night. Hold the crossing, build the camp, and break the western riders before they unite.",
        ],
        outro_win=[
            "Cao Cao's letters sow doubt between Ma Chao and Han Sui, and the western alliance falls apart. Cao Cao takes Guanzhong with little more fighting.",
            "Ma Chao flees, but he will return to trouble the northwest for years.",
        ],
        outro_lose=["Ma Chao's riders ride down the camp on the near bank. Cao Cao withdraws in disorder, and Guanzhong stays out of reach."],
        objectives=[
            obj(1, "Secure the camp on the far bank", "capture", True, "far_bank_camp"),
            obj(2, "Defeat Ma Chao", "defeat", True, "ma_chao"),
            obj(3, "Keep Cao Cao alive at the crossing", "protect", False, "cao_cao"),
            obj(4, "Defeat 380 soldiers", "kos", False, "", count=380),
        ],
        rewards=dict(gold=1100, xp=900, unlock_heroes=["ma_chao", "sima_yi"], unlock_campaigns=["hefei"]),
        par=dict(time=600, kos=400),
        map=dict(theme="canyon", size=[240, 180], seed=211, time="dusk", weather="clear", music="battle_06"),
    ),
    "hefei": dict(
        title="The Defense of Hefei", title_cn="合肥之戰", year=215,
        place="Hefei, on the Huai River", kingdom="wei", default_heroes=["zhang_liao"],
        intro=[
            "In 215 Cao Cao marched west to Hanzhong and left only a small garrison at Hefei, under Zhang Liao, Li Dian, and Yue Jin. Sun Quan saw his chance and brought a very large army against the city.",
            "Cao Cao had left a sealed order. It told the officers to sally out against the enemy if Sun Quan came. Zhang Liao read it and chose to strike before the Wu army could settle in.",
            "At dawn eight hundred picked men follow him out of the gate. Cut your way to Sun Quan's banner, break the first camp, and make the Wu army feel the city's teeth.",
        ],
        outro_win=[
            "Sun Quan flees to a hill, then crosses back at Xiaoyao Ford with his guards falling around him. For years afterward, Wu parents are said to have frightened their children with the general's name.",
            "Cao Cao raises Zhang Liao to high rank.",
        ],
        outro_lose=["The sortie is cut off and the gate is shut behind it. Hefei falls, and the line of the Huai River collapses."],
        objectives=[
            obj(1, "Reach the banner of Sun Quan", "reach", True, "wu_banner"),
            obj(2, "Defeat the Wu vanguard captain Ling Tong", "defeat", True, "ling_tong"),
            obj(3, "Keep the gate of Hefei open", "defend_base", False, "hefei_gate"),
            obj(4, "Defeat 350 soldiers", "kos", False, "", count=350),
        ],
        rewards=dict(gold=1200, xp=1000, unlock_heroes=["taishi_ci", "zhen_ji", "cai_wenji"], unlock_campaigns=["dingjun"]),
        par=dict(time=540, kos=350),
        map=dict(theme="castle_town", size=[220, 170], seed=215, time="dawn", weather="fog", music="battle_07"),
    ),
    "dingjun": dict(
        title="The Battle of Mount Dingjun", title_cn="定軍山之戰", year=219,
        place="Mount Dingjun, Hanzhong", kingdom="shu", default_heroes=["huang_zhong", "liu_bei"],
        intro=[
            "By 219 Liu Bei had taken Yi Province and was fighting Cao Cao for Hanzhong, the gateway to Shu. Cao Cao's general Xiahou Yuan held Mount Dingjun with fortified camps on the slopes.",
            "Fa Zheng studied the ground and advised Liu Bei to strike from the heights. Huang Zhong, already past sixty, asked to lead the attack, and no one could talk him out of it.",
            "When the drums sound, charge down the slope, burn the outer stockades, and cut down Xiahou Yuan. Fa Zheng waits on the hill and signals with a red flag.",
        ],
        outro_win=[
            "Xiahou Yuan falls, and Cao Cao's army loses its heart. Within months Cao Cao withdraws from Hanzhong, and Liu Bei takes the title King of Hanzhong.",
            "Huang Zhong is named General of the Rear.",
        ],
        outro_lose=["The charge fails on the broken slope, and Xiahou Yuan's archers cut down the line. Liu Bei falls back to Yangping Pass and waits for a better day."],
        objectives=[
            obj(1, "Burn the outer stockades", "capture", True, "outer_stockades"),
            obj(2, "Defeat Xiahou Yuan", "defeat", True, "xiahou_yuan"),
            obj(3, "Protect the strategist Fa Zheng", "protect", False, "fa_zheng"),
            obj(4, "Defeat 340 soldiers", "kos", False, "", count=340),
        ],
        rewards=dict(gold=1300, xp=1100, unlock_heroes=["lu_xun", "sun_shangxiang"], unlock_campaigns=["yiling"]),
        par=dict(time=600, kos=340),
        map=dict(theme="snow", size=[220, 170], seed=219, time="dawn", weather="snow", music="battle_08"),
    ),
    "yiling": dict(
        title="The Fire at Yiling", title_cn="夷陵之戰", year=222,
        place="Yiling, on the upper Yangtze", kingdom="wu", default_heroes=["lu_xun"],
        intro=[
            "After Wu took Jing Province and killed Guan Yu, Liu Bei led a great army east in 222 to take revenge. He pushed through the gorges of the Yangtze and set up a long line of camps near Yiling.",
            "Lu Xun, young and unproven, was given command of the Wu army. He refused every call to fight, drew back from the gorges, and let the Shu soldiers sit through the hot summer.",
            "At last the camps stand dry and weary, linked through the forest by wooden palisades. Torch the camps one by one, and drive Liu Bei's army back to Baidi.",
        ],
        outro_win=[
            "The fires run through the forest from camp to camp, and Liu Bei's army is destroyed. He escapes to Baidi, sick and ashamed, and dies there the next year.",
            "Lu Xun halts the pursuit, knowing that Wei may attack from the north.",
        ],
        outro_lose=["The torches go out too soon and the Shu army reforms. Liu Bei's anger carries him through the gorges, and the heart of Wu lies open."],
        objectives=[
            obj(1, "Burn the chain of Shu camps", "capture", True, "shu_camps", count=5),
            obj(2, "Defeat the Shu commander Feng Xi", "defeat", True, "feng_xi"),
            obj(3, "Hold the line until the fire spreads", "survive", False, "", time=240),
            obj(4, "Defeat 420 soldiers", "kos", False, "", count=420),
        ],
        rewards=dict(gold=1400, xp=1200, unlock_heroes=["da_qiao", "xiao_qiao"], unlock_campaigns=["wuzhang"]),
        par=dict(time=540, kos=420),
        map=dict(theme="forest_fire", size=[240, 180], seed=222, time="dusk", weather="ash", music="battle_09"),
    ),
    "wuzhang": dict(
        title="The Stand at Wuzhang Plains", title_cn="五丈原之戰", year=234,
        place="Wuzhang Plains, Qishan", kingdom="shu", default_heroes=["zhuge_liang"],
        intro=[
            "In 234 Zhuge Liang led the army of Shu north for the last time. He camped on the Wuzhang Plains by the Wei River and had his soldiers plant crops, so that his army could stay as long as it needed.",
            "Sima Yi, commanding Wei, would not fight. He kept to his camps, and when Zhuge Liang sent him a woman's headdress as an insult, he only smiled and waited.",
            "Zhuge Liang is ill, and time runs short. Draw the Wei riders into the open, take the northern fort, and break Sima Yi's line before the autumn winds end the campaign.",
        ],
        outro_win=[
            "The Wei camps fall back, and the banner of Shu still flies over the plains. Zhuge Liang does not live to see the winter. He dies in his tent, and the army withdraws in good order.",
            "Wei's soldiers dare not pursue, and the saying runs that a dead Zhuge frightened a living Sima Yi.",
        ],
        outro_lose=["The northern fort holds, and Sima Yi's patience wins the day. The army of Shu withdraws sick and hungry through the Qin Mountains."],
        objectives=[
            obj(1, "Take the northern fort", "capture", True, "north_fort"),
            obj(2, "Defeat the Wei general Guo Huai", "defeat", True, "guo_huai"),
            obj(3, "Keep the supply wagons safe", "protect", False, "supply_wagons"),
            obj(4, "Hold the plains until the wind turns", "survive", False, "", time=600),
        ],
        rewards=dict(gold=1600, xp=1400, unlock_heroes=["meng_huo", "zhurong"], unlock_campaigns=[]),
        par=dict(time=720, kos=450),
        map=dict(theme="mountain", size=[260, 200], seed=234, time="dawn", weather="fog", music="battle_10"),
    ),
}


# ---------------------------------------------------------------------------
# builders
# ---------------------------------------------------------------------------
def hex_mix(a, b, t):
    ca = [int(a[i:i + 2], 16) for i in (1, 3, 5)]
    cb = [int(b[i:i + 2], 16) for i in (1, 3, 5)]
    return "#%02x%02x%02x" % tuple(round(x + (y - x) * t) for x, y in zip(ca, cb))


def build_hero(h):
    (hid, name, name_cn, courtesy, kingdom, gender, title, bio, quotes, stats, diff, height,
     stance, element, pal, moves) = h
    names = moves.split("|")
    assert len(names) == 15, (hid, len(names))
    return {
        "id": hid, "name": name, "name_cn": name_cn, "courtesy": courtesy, "kingdom": kingdom,
        "gender": gender, "title": title, "bio": bio,
        "quote_start": quotes[0], "quote_win": quotes[1], "quote_defeat": quotes[2],
        "stats": {"hp": stats[0], "atk": stats[1], "def": stats[2], "speed": stats[3], "musou": stats[4]},
        "difficulty": diff, "height": height, "weapon": hid, "stance": stance, "element": element,
        "palette": dict(zip(["main", "accent", "metal", "trim", "fx", "fx2"], pal)),
        "moves": {mid: {"name": n} for mid, n in zip(MOVE_IDS, names)},
    }


def build_weapon(i, h):
    hid, hero_name = h[0], h[1]
    stance, element, pal = h[12], h[13], h[14]
    w = WEAPONS[hid]
    v = ((i * 7) % 5 - 2) * 0.01
    r = ((i * 3) % 3 - 1) * 0.01
    s = ((i * 5) % 3 - 1) * 0.005
    atk = [1.0, 1.15 + v, 1.32 + v, 1.55 + v]
    reach = [1.0, 1.07 + r, 1.16 + r, 1.27 + r]
    speed = [1.0, 1.03 + s, 1.08 + s, 1.13 + s]
    glow = [0.0, 0.1, 0.4, 0.9]
    cost = [0, 600, 1500, 3200]
    elem = ["none", "none", element, element]
    skills = ["none"] + list(w["skills"])
    mix_t = [0.0, 0.3, 0.65, 1.0]
    tiers = []
    for t in range(4):
        tiers.append({
            "name": w["tiers"][t], "atk": round(atk[t], 2), "reach": round(reach[t], 2),
            "speed": round(speed[t], 3), "element": elem[t], "skill": skills[t],
            "glow": glow[t], "cost": cost[t], "tint": hex_mix(pal[2], pal[4], mix_t[t]),
        })
    return {
        "id": hid, "hero": hid, "name": w["name"], "name_cn": w["name_cn"], "type": w["type"],
        "grip": GRIP[stance], "lore": w["lore"], "length": w["length"], "dual": stance == "dual",
        "tiers": tiers,
    }


def build_campaign(order, cid, c):
    return {
        "id": cid, "order": order, "title": c["title"], "title_cn": c["title_cn"], "year": c["year"],
        "place": c["place"], "kingdom": c["kingdom"], "default_heroes": c["default_heroes"],
        "intro": c["intro"], "outro_win": c["outro_win"], "outro_lose": c["outro_lose"],
        "objectives": c["objectives"], "rewards": c["rewards"], "par": c["par"], "map": c["map"],
    }


def write_json(path, obj_):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(obj_, f, ensure_ascii=False, indent="\t")
        f.write("\n")


def main():
    shutil.copyfile(REAL_INDEX, os.path.join(HERE, "index.json"))
    with open(REAL_INDEX, encoding="utf-8") as f:
        index = json.load(f)
    hero_ids = [i for k in ("shu", "wei", "wu", "other") for i in index["heroes"][k]]
    assert [h[0] for h in HEROES] == hero_ids, "hero table order must follow index.json"
    assert list(CAMPAIGNS) == index["campaigns"], "campaign table order must follow index.json"
    assert set(WEAPONS) == set(hero_ids)
    for i, h in enumerate(HEROES):
        write_json(os.path.join(HERE, "heroes", h[0] + ".json"), build_hero(h))
        write_json(os.path.join(HERE, "weapons", h[0] + ".json"), build_weapon(i, h))
    for n, (cid, c) in enumerate(CAMPAIGNS.items(), start=1):
        write_json(os.path.join(HERE, "campaigns", cid + ".json"), build_campaign(n, cid, c))
    print("wrote", len(HEROES), "heroes,", len(HEROES), "weapons,", len(CAMPAIGNS), "campaigns")


if __name__ == "__main__":
    main()
