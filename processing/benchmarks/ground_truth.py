"""What the analysis should find: ground truth of 75 broadcasts, read off their
frames by eye to a quarter second (times without a fraction: to one second), 23
of S24's 36 games before the present detector had seen them (CLAUDE.md, "Ground
Truth").

cards   the card viewing (看牌), the seat tour or the split screen; two after a re-deal
nights  each night, from the red light coming on to it going off. The night after a
        deal starts where its card viewing ends
first   instead of `nights` where only the first night was checked
also    {night: span} that is right as well
late    {night: seconds} its end may be this late: no change of the light shows dawn
boards  showings of the role board (every player's role) in the middle of the game
roles   seats 1-12 as their labels read; * = on the wolves' side, which its name
        doesn't tell (a 混血儿 takes the side of the player it chose)
hidden  a hidden-roles broadcast: the labels read 未知
"""

GAMES = {
    # ── S21 ──
    # the game ends with its last night
    "ZusP81Ycn-U": dict(game="S21E01 G2", cards="6:38-7:27",
        nights="7:26.75-11:27.75 1:22:47.75-1:27:10.5 1:27:46.5-1:30:04.75 1:44:50.25-1:45:34.5",
        roles="狼人 平民 狼人 平民 守卫 狼人 狼王 女巫 预言家 猎人 平民 平民"),
    # the tour is found ~2.5 s early: a failed green-screen key splits the commentators' shot before it
    "Xk65eicHSyw": dict(game="S21E01 G3", cards="15:58-16:40",
        nights="16:40.25-21:07.5 42:11.5-46:00 1:10:52.25-1:13:35.5 1:29:20-1:31:20.25",
        roles="平民 狼王 女巫 狼人 预言家 平民 平民 守卫 狼人 平民 骑士 狼人"),
    # the last night ends the game; the table shows red once more for 4 s after a close-up at 2:25:42
    "-ESYZWvQMH4": dict(game="S21E02 G2", cards="7:35-8:18",
        nights="8:18.25-12:23.5 1:13:09-1:16:19.25 1:46:05.5-1:48:24.75 2:09:13.25-2:11:05.75 2:25:16.25-2:25:55.25",
        also={4: "2:25:16.25-2:25:42.25"},
        roles="平民 狼人 平民 猎人 狼人 摄梦人 狼王 盗宝大师 平民 平民 毒师 蒙面人"),
    "65R0r19JyYk": dict(game="S21E03 G3", cards="11:44-12:27",
        nights="12:27.25-17:05 29:40.75-33:01.75 33:30.75-36:03 58:07.75-1:00:30.75",
        roles="狼人 平民 猎人 女巫 机械狼 通灵师 平民 平民 狼人 平民 守卫 狼人"),
    "ieLaR4NBPz4": dict(game="S21E04 G3", cards="10:28-11:10",
        nights="11:10.25-15:07.75 34:30.5-38:47.25 39:19.5-42:21",
        roles="女巫 平民 狼人 平民 狼人 守卫 机械狼 狼人 平民 通灵师 平民 猎人"),
    # dealt twice; the first night (7:26-8:24) was broken off
    "EC-1bimFjo4": dict(game="S21E05 G2", cards="6:48-7:26 15:06-15:44",
        nights="7:25.75-8:23.5 15:43.75-18:50 28:10.5-32:38.25 33:15.5-36:47.5 46:23.75-48:34",
        roles="平民 狼人 女巫 狼人 白神 舞者 平民 狼人 假面 平民 平民 预言家"),
    "WkVPdddUiio": dict(game="S21E05 G4", cards="5:24-6:05",
        nights="6:04.75-9:52.25 58:13-1:01:12.25 1:31:10.25-1:32:59 1:59:11.25-2:00:48.5",
        roles="猎人 平民 平民 平民 狼人 机械狼 通灵师 平民 守卫 狼人 狼人 女巫"),
    # S21 draws the wolves' side as black bears, not as red ribbons
    "F2J0QK_3gUo": dict(game="S21E06 G1", cards="9:35-10:22",
        nights="10:22.25-14:13.5 28:10-31:19.5 31:47.75-34:27.5 59:32-1:00:40.25",
        roles="白神 狼人 平民 女巫 狼人 狼人 混血儿* 狼人 平民 猎人 平民 预言家"),
    "Jnf_dLaVNMU": dict(game="S21E07 G3", cards="10:54-11:42",
        nights="11:42.25-15:12.75 42:48.75-47:00.75",
        roles="狼人 狼人 守卫 通灵师 平民 平民 机械狼 平民 平民 狼人 女巫 猎人"),
    # ── S22 ──
    # the 30 s day 28:27-28:57 is lit purple on the table shot; the game ends on day 5
    "d3jNiPSqMuI": dict(game="S22E47 G1", cards="7:06-7:42",
        nights="7:42.25-11:48.25 25:44.5-28:26.75 28:57-30:46.75 38:11.75-39:50",
        roles="预言家 白神 平民 狼人 狼人 狼人 平民 平民 女巫 狼人 混血儿 猎人"),
    # commentators over the night until 13:32, the table red until 13:34
    "iDD3JgXWA-0": dict(game="S22E47 G2", cards="8:29-9:09", hidden=True,
        first="9:09-13:35"),
    # the commentators cover the whole night
    "7SG4f3ZpZP0": dict(game="S22E47 G3", cards="8:48-9:26", hidden=True,
        first="9:26-13:49"),
    # the commentators cover the whole night
    "Im5713oy3b4": dict(game="S22E48 G1", cards="8:00-8:36", hidden=True,
        first="8:36-12:35"),
    # night 1 has no red light and no screen picture: it is ended at the first player sidebar, ~35 s late
    "9Yij3uRUp1M": dict(game="S22E48 G2", cards="7:50-8:44",
        nights="8:43.5-13:17 51:33.25-56:48.75 1:00:37-1:03:14.75", late={0: 40},
        roles="狼人 摄梦人 平民 平民 猎人 平民 狼人 典狱长* 平民 预言家 女巫 狼人"),
    "Dv0dRH80XGo": dict(game="S22E48 G3", cards="6:40-7:21",
        nights="7:21-12:05.5 1:09:17.25-1:13:08.25 1:14:20.75-1:16:57.25",
        roles="机械狼 平民 守卫 平民 平民 狼人 女巫 通灵师 狼人 狼人 猎人 平民"),
    "zHCN-nyQ9jA": dict(game="S22E49 G1", cards="6:43-7:26",
        nights="7:26-11:28.75 58:47.75-1:00:54.25 1:03:07.5-1:04:35",
        roles="猎人 狼人 女巫 平民 平民 狼人 预言家 平民 白神 混血儿* 狼人 狼人"),
    "02bLRRi6RZk": dict(game="S22E49 G2", cards="5:49-6:30",
        nights="6:29.5-10:52.25 1:04:54.25-1:08:59.5",
        roles="狼人 狼人 平民 女巫 诡术师 平民 狼人 平民 魔术师 预言家 平民 定序王子"),
    # so is the 23 s day 27:15-27:38; the game ends on day 5
    "zla5T_T4UKQ": dict(game="S22E49 G3", cards="6:15-6:54",
        nights="6:54.25-11:18 20:15-24:13.5 24:54.5-27:14.75 27:37.75-30:15.25",
        roles="平民 平民 狼人 猎人 狼人 守卫 平民 平民 女巫 通灵师 狼人 机械狼"),
    # ── S23 ──
    # the 26 s day 2 at 1:03:46 is a self-destruct
    "xNDz6SStaLo": dict(game="S23E24 G1", cards="8:37-9:17",
        nights="9:16.75-13:13 1:00:40.25-1:03:45.25 1:04:14-1:05:54.5",
        roles="狼人 平民 狼人 预言家 女巫 猎人 平民 白神 狼人 狼人 混血儿 平民"),
    # dealt twice, the first game abandoned at its first dawn; the commentators cover the second deal's night
    # 1; a 24 s day at 1:31:57
    "QNxo5hmWLN0": dict(game="S23E24 G2", cards="6:27-7:03 16:39-17:20", hidden=True,
        nights="7:03.25-9:46 17:19.75-21:50.25 1:28:35.5-1:31:56.25 1:32:25-1:34:44.5"),
    # dealt twice; the first deal was abandoned at dawn (table red until 9:00), the second deal's night 1 is
    # 14:22-18:13
    "pZ0vo8VRDkA": dict(game="S23E24 G3", cards="7:28-8:05 13:47-14:23", hidden=True,
        first="8:05-9:00"),
    "bzsBWNpIwpo": dict(game="S23E25 G1", cards="10:24-11:10",
        nights="11:09.75-14:59 1:04:07.75-1:06:39.5 1:12:21.25-1:14:00.75",
        roles="白神 平民 狼人 预言家 猎人 混血儿* 狼人 平民 平民 女巫 狼人 狼人"),
    "fgw-4eUV0JE": dict(game="S23E25 G2", cards="5:45-6:21",
        nights="6:20.75-10:23.25 1:17:54.25-1:20:53.25",
        roles="平民 魔术师 定序王子 诡术师 狼人 狼人 狼人 平民 平民 平民 女巫 预言家"),
    # the commentators cover the whole night
    "HpIM5xTU-t8": dict(game="S23E25 G3", cards="6:17-6:56", hidden=True,
        first="6:56-11:50"),
    "X5J6PIMh368": dict(game="S23E26 G1", cards="6:28-7:07",
        nights="7:07.25-11:32.75",
        roles="狼人 狼人 平民 猎人 平民 混血儿 白神 女巫 平民 预言家 狼人 狼人"),
    # days of 30 s and 28 s after self-destructs (dawn and nightfall on the studio screen)
    "3oifxz_xLr4": dict(game="S23E26 G2", cards="6:37-7:15",
        nights="7:14.75-11:15.25 49:58-52:40.25 53:11.25-54:36.75 55:07.5-55:52",
        roles="女巫 平民 狼人 白神 平民 平民 预言家 假面 舞者 狼人 平民 狼人"),
    # night 1 holds a 152 s discussion of the wolves without the table; a 34 s day at 30:00
    "40RdPP2AuMs": dict(game="S23E26 G3", cards="7:14-7:52",
        nights="7:51.75-13:44.25 26:23-29:58.5 30:32.25-33:24.75",
        roles="机械狼 猎人 狼人 平民 通灵师 狼人 守卫 平民 狼人 女巫 平民 平民"),
    "CBZfebaxD0E": dict(game="S23E26 G4", cards="7:30-8:07",
        nights="8:07.25-13:15.25 58:52.75-1:01:54.75 1:09:50-1:12:27.25",
        roles="狼人 女巫 通灵师 守卫 猎人 狼人 平民 狼人 机械狼 平民 平民 平民"),
    # the game ends 22 s into night 3
    "40WQgtMozXM": dict(game="S23E28 G1", cards="10:15-10:39",
        nights="10:39.25-14:49.75 1:06:36.5-1:09:11.5 1:25:50.75-1:26:13.25",
        roles="狼人 猎人 狼人 平民 白神 混血儿 预言家 平民 女巫 狼人 狼人 平民"),
    "VP2EVqrsWOE": dict(game="S23E28 G2", cards="7:49-8:11",
        nights="8:10.75-12:48.25 1:09:08.5-1:12:10.25",
        roles="狼人 诡术师 魔术师 定序王子 狼人 女巫 平民 平民 平民 平民 预言家 狼人"),
    # night 5 happens behind a split screen: no red light, only the sound tells it (found 2026-12-31)
    "8myFCIe-Yeo": dict(game="S23E28 G3", cards="4:51-5:14",
        nights="5:14.5-9:28.75 21:35.5-25:34 26:24-28:54.5 50:01.25-52:00.75 1:10:17-1:12:20", late={4: 10},
        roles="狼人 平民 平民 平民 守卫 平民 通灵师 猎人 机械平民 狼人 女巫 狼人"),
    "fKAPQrNC8nA": dict(game="S23E29 G1", cards="9:12-9:33",
        nights="9:33.25-13:12.75 42:23.25-45:04 1:05:41.5-1:07:43.5",
        roles="女巫 狼人 狼人 狼人 平民 平民 平民 预言家 白神 混血儿* 狼人 猎人"),
    "HYxFL5DLI8Y": dict(game="S23E29 G2", cards="7:10-7:33",
        nights="7:33.25-11:49.25 1:15:45.25-1:17:51 1:21:08.75-1:22:03.5",
        roles="猎人 平民 平民 狼王 蒙面人 摄梦人 盗宝毒师 狼人 通灵师 狼人 平民 平民"),
    # cuts from the split screen straight to the commentators, no red light at all in night 1
    "fMxD6khxj2Q": dict(game="S23E29 G3", cards="7:16-7:41", hidden=True,
        first="7:41-11:57"),
    "gPEMDSyCy7c": dict(game="S23E38 G3", cards="7:58.25-8:18.75",
        nights="8:18.75-13:52.25 21:51-25:34.25 25:59.5-29:27.25",
        roles="平民 狼人 通灵师 平民 女巫 机械双刀 狼人 狼人 平民 守卫 平民 猎人"),
    "nvvPdLSQJSQ": dict(game="S23E38 G4", cards="6:43.75-7:04.75",
        nights="7:04.75-11:07.5 22:25.5-26:15 26:51.25-29:47.5 51:48.25-53:50.75 1:08:16.75-1:09:19",
        roles="女巫 狼人 猎人 平民 平民 狼人 机械双刀 通灵师 狼人 守卫 平民 平民"),
    "sQaYuKauhYI": dict(game="S23E39 G1", cards="6:08.75-6:36.75",
        nights="6:36.75-10:24.75 14:50.75-18:09 18:36.25-20:40 38:35.5-40:17.25",
        roles="平民 狼人 狼人 女巫 平民 白神 混血儿 猎人 狼人 预言家 狼人 平民"),
    "z3zeYu4Gza4": dict(game="S23E39 G2", cards="7:38.25-8:02.25",
        nights="8:02.25-12:12.75 53:36.75-56:44.25 1:12:48.25-1:15:49 1:23:25.5-1:25:04.75",
        roles="平民 摄梦人 盗宝通灵 狼人 猎人 平民 毒师 狼王 平民 蒙面人 平民 狼人"),
    "QXEe-uvsBNc": dict(game="S23E39 G3", cards="6:09.75-6:27.75",
        nights="6:27.75-11:58.5 1:17:00.75-1:20:41 1:26:43.25-1:29:11.25",
        roles="女巫 守卫 平民 平民 狼人 通灵师 平民 平民 机械平民 狼人 猎人 狼人"),
    # ── S24 ──
    "9trP-RtfvpM": dict(game="S24E01 G1", cards="11:10.75-11:14.75",
        nights="11:14.75-16:25.25 1:05:14.25-1:08:09.75 1:08:39.75-1:10:40.25",
        roles="猎人 女巫 狼人 预言家 狼人 白神 平民 平民 狼人 狼人 平民 平民"),
    # 1:02:15-1:08:50 is daytime without the sidebar (a duel, last words)
    "JX-sn79Vi54": dict(game="S24E01 G2", cards="11:52.5-12:15.5",
        nights="12:15.5-15:40.75 1:08:52.5-1:10:33.5 1:11:20-1:12:41.5",
        roles="平民 平民 平民 狼王 狼人 狼人 预言家 平民 守卫 狼人 骑士 女巫"),
    "Fy7SqPRNOWE": dict(game="S24E01 G3", cards="12:32.25-12:52.5",
        nights="12:52.5-17:09.75 1:17:06-1:20:18.25",
        roles="猎人 平民 通灵师 狼人 守卫 狼人 女巫 机械守卫 狼人 平民 平民 平民"),
    # a player is introduced in front of a red picture before the card viewing
    "9Okwmsf7-rs": dict(game="S24E02 G1", cards="7:52.25-9:13.75",
        nights="9:13.75-13:23.75 25:58.75-28:39 29:08.25-30:56.75 51:31.75-53:03.5",
        roles="狼人 猎人 狼人 混血儿 平民 白神 平民 平民 女巫 狼人 狼人 预言家"),
    "bjIaF6k9z1o": dict(game="S24E02 G2", cards="7:00.75-8:15.75",
        nights="8:15.75-11:19.75 27:44.75-31:19.25 31:47.75-34:30.75",
        roles="舞者 狼人 预言家 白神 平民 狼人 平民 狼人 平民 平民 女巫 假面"),
    "Q9O9l40f8Z0": dict(game="S24E02 G3", cards="7:41.25-8:04.25",
        nights="8:04.25-11:59.75 1:10:19.5-1:13:28.25",
        roles="平民 女巫 狼人 通灵师 平民 狼人 平民 机械双刀 狼人 猎人 平民 守卫"),
    "SERfZHag4LM": dict(game="S24E02 G4", cards="5:13.75-5:34.25",
        nights="5:34.25-8:57.75 26:59.75-30:31.75 30:55.75-32:44.75",
        roles="机械通灵 平民 平民 平民 女巫 狼人 通灵师 猎人 狼人 狼人 平民 守卫"),
    "FTVwxeGNBWA": dict(game="S24E03 G1", cards="6:02.75-6:50.75",
        nights="6:50.75-10:52.75 25:45.25-28:56.25 29:19.25-32:00.75",
        roles="预言家 平民 狼人 平民 猎人 女巫 混血儿 平民 狼人 狼人 狼人 白神"),
    # night 2 has a false start: the light goes off again 57:06.75-57:29.5, without a dawn picture. The role
    # board is shown for 2 s in day 1
    "kYxXAhwJpFI": dict(game="S24E03 G2", cards="5:50.75-6:09.5",
        nights="6:09.5-10:46.5 56:55.75-1:01:42.25 1:02:17.75-1:05:36.5",
        also={1: "57:29.5-1:01:42.25"}, boards="11:22.75-11:25",
        roles="盗宝摄梦 毒师 平民 平民 狼王 通灵师 平民 平民 狼人 猎人 蒙面人 狼人"),
    "3sTV_Y0GI2A": dict(game="S24E03 G3", cards="7:18.75-7:40.75",
        nights="7:40.75-12:38.25 33:22-36:20.75 36:45.25-37:32.25",
        roles="猎人 女巫 机械双刀 守卫 通灵师 平民 狼人 狼人 狼人 平民 平民 平民"),
    "_jX7sZiQD0E": dict(game="S24E03 G4", cards="6:27.75-6:46.25",
        nights="6:46.25-11:21.75 1:01:45.75-1:04:38.75 1:05:11.75-1:07:42.25",
        roles="猎人 狼人 平民 守卫 女巫 平民 狼人 通灵师 机械平民 狼人 平民 平民"),
    "rLTVFJ4ir7Y": dict(game="S24E04 G1", cards="7:19.75-8:26.75",
        nights="8:26.75-12:48.25 59:02.25-1:02:50.25 1:03:25.5-1:04:42.25",
        roles="狼人 平民 狼人 猎人 平民 预言家 女巫 狼人 白神 平民 混血儿 狼人"),
    "JM1Eb9OF3zk": dict(game="S24E04 G2", cards="6:47.75-7:57.75",
        nights="7:57.75-13:17.5 46:51.25-51:40.75 1:14:20.25-1:17:59.75 1:33:53.25-1:35:46.75",
        roles="狼人 诡术师 狼人 魔术师 女巫 平民 平民 定序王子 平民 狼人 平民 预言家"),
    # daytime without the sidebar 1:13:42-1:15:40; a note of 13 characters on the right
    "_w_gVlhWDYo": dict(game="S24E04 G3", cards="5:47.25-7:05.75",
        nights="7:05.75-11:45.25 1:18:03.25-1:21:49.75 1:50:00.75-1:51:53.25 1:52:21.75-1:53:08.25",
        roles="平民 平民 平民 狼人 女巫 通灵师 平民 猎人 狼人 守卫 机械平民 狼人"),
    "3bknvsJPJlM": dict(game="S24E05 G1", cards="5:08.25-6:20.75",
        nights="6:20.75-10:06.25 1:03:57.25-1:06:41.75 1:12:52.75-1:15:33.25",
        roles="预言家 平民 平民 狼人 猎人 混血儿 白神 女巫 狼人 平民 狼人 狼人"),
    "ap73RITWMgs": dict(game="S24E05 G2", cards="7:21.25-8:31.25",
        nights="8:31.25-12:06.75 25:35.25-30:23.25 30:50.25-34:12.75 55:42.25-58:08.25",
        roles="平民 诡术师 狼人 平民 预言家 女巫 狼人 定序王子 平民 平民 魔术师 狼人"),
    "Lj0QV7h8uZg": dict(game="S24E05 G3", cards="6:17.75-6:43.75",
        nights="6:43.75-10:43.75 58:54.25-1:02:49.75 1:03:23.25-1:05:30.25",
        roles="狼人 守卫 猎人 平民 狼人 平民 通灵师 女巫 平民 机械通灵 平民 狼人"),
    "denwMq6oC1M": dict(game="S24E06 G1", cards="6:41.75-7:58.75",
        nights="7:58.75-11:58.75 1:14:00.25-1:15:49.75",
        roles="狼人 女巫 狼人 预言家 狼人 平民 猎人 平民 混血儿* 狼人 白神 平民"),
    # the commentators' set also shows during day 1 (37:40, 1:02:40)
    "ldcECra1ysE": dict(game="S24E06 G2", cards="6:58.75-7:21.25",
        nights="7:21.25-12:11.25 50:53.75-55:08.75 1:18:31.75-1:22:22.75",
        roles="摄梦人 平民 猎人 平民 通灵师 狼人 毒师 狼人 盗宝蒙面 平民 平民 狼王"),
    "kH3lithvF0g": dict(game="S24E06 G3", cards="9:18.75-9:40.25",
        nights="9:40.25-14:35.75 36:36-40:39.75 42:21.75-45:47.75 47:52.25-49:08.75",
        roles="猎人 女巫 平民 平民 狼人 狼人 狼人 通灵师 平民 守卫 平民 机械平民"),
    "dR17iVtDcVw": dict(game="S24E07 G1", cards="10:32.25-10:59.75",
        nights="10:59.75-15:40.75 57:29.75-1:00:40.75 1:01:19.75-1:03:23.25 1:23:06.25-1:24:43.25",
        roles="狼人 狼人 平民 猎人 混血儿* 预言家 女巫 狼人 狼人 平民 白神 平民"),
    "ZI7ptdcUl58": dict(game="S24E07 G2", cards="6:02.25-6:25.25",
        nights="6:25.25-10:44.5 1:07:27.25-1:11:11.5",
        roles="白神 狼人 预言家 平民 女巫 狼人 狼人 假面 平民 舞者 平民 平民"),
    "1b4VahJw1-0": dict(game="S24E07 G3", cards="6:46.75-7:06.25",
        nights="7:06.25-11:33.25",
        roles="平民 守卫 平民 猎人 狼人 狼人 女巫 通灵师 平民 狼人 平民 机械双刀"),
    # Christmas set and sidebar. Night 3 has no red light: from the nightfall picture on the studio screen to
    # the dawn picture
    "xfqUDlMymz0": dict(game="S24E08 G1", cards="6:30.5-7:43.5",
        nights="7:43.5-11:36.5 50:14.5-52:50.5 53:22.75-56:38", late={2: 15},
        roles="平民 猎人 狼人 狼人 预言家 混血儿 女巫 平民 狼人 白神 平民 狼人"),
    # dealt twice; the first deal was abandoned at its first dawn, commentators 13:30-19:42. Christmas set
    "Jsvgd6a3vQM": dict(game="S24E08 G2", cards="5:31.75-6:46.25 19:42.25-20:54.25",
        nights="6:46.25-12:16.25 20:54.25-25:40.75 1:23:01.75-1:28:05.25 1:37:06.25-1:42:12.75 1:46:12.75-1:48:31.75",
        roles="预言家 女巫 狼人 狼人 平民 平民 定序王子 狼人 魔术师 平民 平民 诡术师"),
    # at the end of night 3 the studio shows the nightfall picture by mistake, then the dawn one. Christmas
    # set
    "H7C9S5EGnmQ": dict(game="S24E08 G3", cards="7:22.25-7:47.75",
        nights="7:47.75-13:14.25 27:52.25-33:10.25 33:48.5-37:59.75",
        roles="狼人 平民 通灵师 平民 平民 狼人 守卫 女巫 狼人 平民 猎人 机械通灵"),
    # nights 2 and 3 have no red light (nightfall picture to dawn picture); 25 s of day between nights 3 and 4
    "nvEFzcKIAGI": dict(game="S24E09 G1", cards="5:14.75-6:16.75",
        nights="6:16.75-10:14.25 1:03:43.5-1:06:03 1:25:01.25-1:27:06 1:27:31.25-1:30:13.25",
        roles="混血儿* 平民 狼人 预言家 狼人 平民 白神 猎人 狼人 女巫 狼人 平民"),
    # the commentators' set also shows during day 4 (59:16-1:01:30)
    "5asW7P7cMtk": dict(game="S24E09 G2", cards="7:14.75-8:27.75",
        nights="8:27.75-11:44.25 26:23.25-30:17.75 30:46.75-35:04.75 54:51.75-59:07.75 1:16:15.25-1:17:26.75",
        roles="预言家 狼人 假面 舞者 平民 白神 平民 狼人 狼人 女巫 平民 平民"),
    # dealt twice; the first deal's night was broken off at 7:24 by a cut to the commentators
    "wxB9K2YhKWg": dict(game="S24E09 G3", cards="4:34.75-6:04.75 11:42.25-13:00.25",
        nights="6:04.75-7:24.25 13:00.25-16:56.75 1:03:27.25-1:06:57.75",
        roles="守卫 猎人 狼人 平民 通灵师 狼人 女巫 机械双刀 平民 狼人 平民 平民"),
    "_sVYwlot6HY": dict(game="S24E10 G1", cards="9:56.5-11:13.5",
        nights="11:13.5-14:52.5 30:10.5-32:36.5 33:07.75-34:49.5 56:48.5-57:49.5",
        roles="平民 狼人 预言家 狼人 平民 混血儿* 白神 猎人 平民 狼人 女巫 狼人"),
    # the commentators' set also shows before nights 2 and 4, a 2x2 grid of four players at the end of the
    # last day
    "xPNq6y1-dQ8": dict(game="S24E10 G2", cards="7:57.75-9:19.25",
        nights="9:19.25-13:37 1:14:09.75-1:17:36.75 1:30:05.75-1:32:59 1:36:24.25-1:38:39",
        roles="蒙面人 盗宝毒师 猎人 平民 平民 摄梦人 通灵师 狼人 狼人 平民 狼王 平民"),
    "gYn3CEE8kaQ": dict(game="S24E10 G3", cards="5:58.75-7:22.75",
        nights="7:22.75-11:06.25 1:07:30.75-1:11:28.75 1:27:07.25-1:29:30.25 1:29:58.25-1:30:51.25",
        roles="女巫 猎人 狼人 机械平民 狼人 平民 狼人 平民 通灵师 平民 平民 守卫"),
    "JjvX3UfgPwQ": dict(game="S24E11 G1", cards="8:35.75-9:59.25",
        nights="9:59.25-14:39.25",
        roles="狼人 狼人 平民 狼人 平民 猎人 狼人 女巫 白神 预言家 平民 混血儿"),
    "fs50JwGFqsk": dict(game="S24E11 G2", cards="5:45.75-7:09.25",
        nights="7:09.25-12:25.5 1:10:02.5-1:16:11.25",
        roles="定序王子 魔术师 狼人 狼人 女巫 平民 平民 狼人 诡术师 平民 平民 预言家"),
    # a note of 13 characters on the left
    "ZKc73qCOSrE": dict(game="S24E11 G3", cards="7:37.25-9:23.75",
        nights="9:23.75-13:45 1:06:12.75-1:09:35.75 1:26:10.25-1:29:08.75 1:39:33.75-1:41:09",
        roles="女巫 平民 机械双刀 平民 狼人 猎人 狼人 通灵师 守卫 狼人 平民 平民"),
    # the first game with the new year's set and sidebar. The sidebar is gone from 56:51 on, but it stays day until
    # 1:01:38: the eye masks go on and off again, then a player speaks
    "ZwkA-iuSORo": dict(game="S24E12 G1", cards="6:35-7:34.25",
        nights="7:34.25-11:39.5 1:01:38.25-1:04:25.25 1:04:55.5-1:07:22.5 1:07:54-1:09:29.5",
        roles="狼人 混血儿 白神 狼人 平民 预言家 女巫 狼人 狼人 平民 猎人 平民"),
}


def seconds(clock):
    """"1:02:03.5" -> 3723.5"""
    value = 0.0
    for part in clock.split(":"):
        value = value * 60 + float(part)
    return value


def spans(text):
    """"0:10-1:00 1:00:00-1:02:30.5" -> [(10.0, 60.0), (3600.0, 3750.5)]"""
    return [tuple(map(seconds, span.split("-"))) for span in text.split()]
