'use strict';
const REVISION='4leaf-revival-pwa-v197';
// 32 genuinely archived 145×97 original TIS platform images. First offline
// Genesis match must draw the same extracted raised platforms, not replace
// uncached native source art with a CSS placeholder on first room entry.
const NATIVE_OBS_BULK_FILES='1040-00 1040-01 1040-02 1040-03 1040-04 1040-05 1040-06 1040-07 1040-10 1040-18 1040-25 1040-30 1043-00 1043-01 1043-02 1043-03 1043-04 1043-05 1043-06 1043-07 1043-10 1043-18 1043-25 1043-30 1044-00 1044-01 1044-02 1044-03 1044-04 1044-05 1044-06 1044-07 1044-10 1044-18 1044-25 1044-30 1046-00 1046-01 1046-02 1046-03 1046-04 1046-05 1046-06 1046-07 1046-10 1046-18 1046-25 1046-30 1047-00 1047-01 1047-02 1047-03 1047-04 1047-05 1047-06 1047-07 1047-10 1047-18 1047-25 1047-30 1048-00 1048-01 1048-02 1048-03 1048-04 1048-05 1048-06 1048-07 1048-10 1048-18 1048-25 1048-30 1049-00 1049-01 1049-02 1049-03 1049-04 1049-05 1049-06 1049-07 1049-10 1049-18 1049-25 1049-30 1050-00 1050-01 1050-02 1050-03 1050-04 1050-05 1050-06 1050-07 1050-10 1050-18 1050-25 1050-30 1051-00 1051-01 1051-02 1051-03 1051-04 1051-05 1051-06 1051-07 1051-10 1051-18 1051-25 1051-30 1052-00 1052-01 1052-02 1052-03 1052-04 1052-05 1052-06 1052-07 1052-10 1052-18 1052-25 1052-30 1053-00 1053-01 1053-02 1053-03 1053-04 1053-05 1053-06 1053-07 1053-10 1053-18 1053-25 1053-30 1054-00 1054-01 1054-02 1054-03 1054-04 1054-05 1054-06 1054-07 1054-10 1054-18 1054-25 1054-30 1055-00 1055-01 1055-02 1055-03 1055-04 1055-05 1055-06 1055-07 1055-10 1055-18 1055-25 1055-30 1056-00 1056-01 1056-02 1056-03 1056-04 1056-05 1056-06 1056-07 1056-10 1056-18 1056-25 1056-30 1058-00 1058-01 1058-02 1058-03 1058-04 1058-05 1058-06 1058-07 1058-10 1058-18 1058-25 1058-30 1059-00 1059-01 1059-02 1059-03 1059-04 1059-05 1059-06 1059-07 1059-10 1059-18 1059-25 1059-30 1060-00 1060-01 1060-02 1060-03 1060-04 1060-05 1060-06 1060-07 1060-10 1060-18 1060-25 1060-30 1061-00 1061-01 1061-02 1061-03 1061-04 1061-05 1061-06 1061-07 1061-10 1061-18 1061-25 1061-30 1062-00 1062-01 1062-02 1062-03 1062-04 1062-05 1062-06 1062-07 1062-10 1062-18 1062-25 1062-30 1063-00 1063-01 1063-02 1063-03 1063-04 1063-05 1063-06 1063-07 1063-10 1063-18 1063-25 1063-30 1064-00 1064-01 1064-02 1064-03 1064-04 1064-05 1064-06 1064-07 1064-10 1064-18 1064-25 1064-30 1065-00 1065-01 1065-02 1065-03 1065-04 1065-05 1065-06 1065-07 1065-10 1065-18 1065-25 1065-30 1066-00 1066-01 1066-02 1066-03 1066-04 1066-05 1066-06 1066-07 1066-10 1066-18 1066-25 1066-30 1067-00 1067-01 1067-02 1067-03 1067-04 1067-05 1067-06 1067-07 1067-10 1067-18 1067-25 1067-30 1068-00 1068-01 1068-02 1068-03 1068-04 1068-05 1068-06 1068-07 1068-10 1068-18 1068-25 1068-30 1069-00 1069-01 1069-02 1069-03 1069-04 1069-05 1069-06 1069-07 1069-10 1069-18 1069-25 1069-30 1070-00 1070-01 1070-02 1070-03 1070-04 1070-05 1070-06 1070-07 1070-10 1070-18 1070-25 1070-30 1071-00 1071-01 1071-02 1071-03 1071-04 1071-05 1071-06 1071-07 1071-10 1071-18 1071-25 1071-30 1072-00 1072-01 1072-02 1072-03 1072-04 1072-05 1072-06 1072-07 1072-10 1072-18 1072-25 1072-30 1073-00 1073-01 1073-02 1073-03 1073-04 1073-05 1073-06 1073-07 1073-10 1073-18 1073-25 1073-30 1074-00 1074-01 1074-02 1074-03 1074-04 1074-05 1074-06 1074-07 1074-10 1074-18 1074-25 1074-30 1075-00 1075-01 1075-02 1075-03 1075-04 1075-05 1075-06 1075-07 1075-10 1075-18 1075-25 1075-30 1076-00 1076-01 1076-02 1076-03 1076-04 1076-05 1076-06 1076-07 1076-10 1076-18 1076-25 1076-30 1077-00 1077-01 1077-02 1077-03 1077-04 1077-05 1077-06 1077-07 1077-10 1077-18 1077-25 1077-30 1078-00 1078-01 1078-02 1078-03 1078-04 1078-05 1078-06 1078-07 1078-10 1078-18 1078-25 1078-30 1079-00 1079-01 1079-02 1079-03 1079-04 1079-05 1079-06 1079-07 1079-10 1079-18 1079-25 1079-30 1080-00 1080-01 1080-02 1080-03 1080-04 1080-05 1080-06 1080-07 1080-10 1080-18 1080-25 1080-30 1081-00 1081-01 1081-02 1081-03 1081-04 1081-05 1081-06 1081-07 1081-10 1081-18 1081-25 1081-30 1082-00 1082-01 1082-02 1082-03 1082-04 1082-05 1082-06 1082-07 1082-10 1082-18 1082-25 1082-30 1083-00 1083-01 1083-02 1083-03 1083-04 1083-05 1083-06 1083-07 1083-10 1083-18 1083-25 1083-30 1084-00 1084-01 1084-02 1084-03 1084-04 1084-05 1084-06 1084-07 1084-10 1084-18 1084-25 1084-30 1085-00 1085-01 1085-02 1085-03 1085-04 1085-05 1085-06 1085-07 1085-10 1085-18 1085-25 1085-30 1086-00 1086-01 1086-02 1086-03 1086-04 1086-05 1086-06 1086-07 1086-10 1086-18 1086-25 1086-30 1087-00 1087-01 1087-02 1087-03 1087-04 1087-05 1087-06 1087-07 1087-10 1088-00 1088-01 1088-02 1088-03 1088-04 1088-05 1088-06 1088-07 1088-10 1088-18 1088-25 1088-30 1089-00 1089-01 1089-02 1089-03 1089-04 1089-05 1089-06 1089-07 1089-10 1090-00 1090-01 1090-02 1090-03 1090-04 1090-05 1090-06 1090-07 1090-10 1090-18 1090-25 1090-30 1092-00 1092-01 1092-02 1092-03 1092-04 1092-05 1092-06 1093-00 1093-01 1093-02 1093-03 1093-04 1093-05 1093-06 1093-07 1093-10 1093-18 1093-25 1093-30 1094-00 1094-01 1094-02 1094-03 1094-04 1094-05 1094-06 1094-07 1094-10 1095-00 1095-01 1095-02 1095-03 1095-04 1095-05 1095-06 1095-07 1095-10 1095-18 1095-25 1095-30 1096-00 1096-01 1096-02 1097-00 1097-01 1097-02 1097-03 1097-04 1098-00 1098-01 1098-02 1099-00 1099-01 1099-02 1099-03 1099-04 1099-05 1099-06 1099-07 1099-10 1100-00 1100-01 1100-02 1100-03 1100-04 1100-05 1100-06 1100-07 1100-10 1125-00 1125-01 1125-02 1125-03 1125-04 1125-05 1125-06 1125-07 1125-10 1127-00 1127-01 1127-02 1127-03 1127-04 1127-05 1127-06 1127-07 1127-10 1127-18 1127-25 1128-00 1128-01 1128-02 1130-00 1130-01 1130-02 1130-03 1130-04 1130-05 1130-06 1130-07 1130-10 1130-18 1130-25 1131-00 1131-01 1131-02 1131-03 1131-04 1131-05 1131-06 1131-07 1131-10 1131-18 1131-25 1133-00 1133-01 1133-02 1133-03 1133-04 1133-05 1133-06 1133-07 1133-10 1133-18 1134-00 1134-01 1134-02 1134-03 1134-04 1134-05 1134-06 1134-07 1134-10 1134-18 1135-00 1135-01 1135-02 1135-03 1135-04 1135-05 1135-06 1135-07 1135-10 1135-18 1135-25 1136-00 1136-01 1136-02 1136-03 1136-04 1136-05 1136-06 1137-00 1137-01 1137-02 1137-03 1137-04 1137-05 1137-06 1137-07 1138-00 1138-01 1138-02 1138-03 1139-00 1139-01 1139-02 1139-03 1140-00 1140-01 1140-02 1140-03 1140-04 1140-05 1140-06 1140-07 1140-10 1140-18 1140-25 1140-30 1141-00 1141-01 1141-02 1141-03 1141-04 1141-05 1141-06 1141-07 1141-10 1141-18 1142-00 1142-01 1142-02 1142-03 1142-04 1142-05 1142-06 1142-07 1142-10 1142-18 1143-00 1143-01 1143-02 1143-03 1143-04 1143-05 1143-06 1143-07 1143-10 1143-18 1143-25 1143-30 1144-00 1144-01 1144-02 1144-03 1144-04 1144-05 1144-06 1144-07 1144-10 1144-18 1144-25 1144-30 1145-00 1145-01 1145-02 1145-03 1145-04 1145-05 1145-06 1145-07 1145-10 1145-18 1146-00 1146-01 1146-02 1146-03 1147-00 1147-01 1147-02 1147-03 1147-04 1147-05 1147-06 1147-07 1147-10 1147-18 1156-00 1156-01 1156-02 1156-03 1156-04 1156-05 1156-06 1156-07 1156-10 1156-18 1156-25 1156-30 1158-00 1158-01 1158-02 1158-03 1158-04 1158-05 1158-06 1158-07 1158-10 1158-18 1158-25 1158-30 1159-00 1159-01 1159-04 1159-05 1160-00 1160-01 1160-02 1160-03 1160-04 1160-05 1160-06 1160-07 1160-10 1160-18 1161-00 1161-01 1161-02 1161-03 1161-04 1161-05 1161-06 1161-07 1161-10 1161-18 1162-00 1162-01 1162-02 1162-03 1162-04 1162-05 1162-06 1162-07 1162-10 1162-18 1162-25 1162-30 1163-00 1163-01 1163-02 1163-03 1163-04 1163-05 1163-06 1163-07 1163-10 1163-18 1164-00 1164-01 1164-02 1164-03 1164-04 1164-05 1164-06 1164-07 1165-00 1165-01 1165-02 1165-03 1165-04 1165-05 1165-06 1165-07 1166-00 1166-01 1166-02 1166-03 1166-04 1166-05 1166-06 1166-07 1166-10 1166-18 1166-25 1166-30 1167-00 1167-01 1167-02 1167-03 1167-04 1167-05 1167-06 1167-07 1167-10 1167-18 1169-00 1169-01 1169-02 1169-03 1169-04 1169-05 1169-06 1169-07 1169-10 1169-18 1169-25 1169-30 1170-00 1170-01 1170-02 1170-03 1170-04 1170-05 1170-06 1170-07 1171-00 1171-01 1171-02 1171-03 1171-04 1171-05 1171-06 1171-07 1171-10 1171-18 1171-25'.split(' ');
const ORIGINAL_SOURCE_SPR_FILES='roll-00 roll-01 roll-02 roll-03 eventRoll1-00 eventRoll1-01 eventRoll1-02 eventRoll1-03 eventRoll1-04 eventRoll1-05 eventRoll1-06 eventRoll1-07 eventRoll1-08 eventRoll1-09 eventRoll1-10 eventRoll1-11 eventRoll1-12 eventRoll1-13 eventRoll1-14 eventRoll1-15'.split(' ');
const NATIVE_OBS_FRONT_FILES='1040-26 1040-27 1040-28 1040-29 1043-26 1043-27 1043-28 1043-29 1044-26 1044-27 1044-28 1044-29 1046-26 1046-27 1046-28 1046-29 1048-26 1048-27 1048-28 1048-29 1049-26 1049-27 1049-28 1049-29 1051-26 1051-27 1051-28 1051-29 1052-26 1052-27 1052-28 1052-29 1053-26 1053-27 1053-28 1053-29 1054-26 1054-27 1054-28 1054-29 1055-26 1055-27 1055-28 1055-29 1056-26 1056-27 1056-28 1056-29 1058-26 1058-27 1058-28 1058-29 1059-26 1059-27 1059-28 1059-29 1060-26 1060-27 1060-28 1060-29 1061-26 1061-27 1061-28 1061-29 1062-26 1062-27 1062-28 1062-29 1064-26 1064-27 1064-28 1064-29'.split(' ');
const NATIVE_TIS_FILES='0000 0001 0006 0007 0008 0009 0010 0011 0012 0013 0014 0015 0016 0017 0018 0019 0020 0021 0022 0023 0024 0025 0026 0027 0028 0029 0030 0031 0035 0041 0043 0046'.split(' ');
const EMBEDDED_DIE_OFFLINE=[
 ['obs-1171-c0',16],['obs-1171-c1',16],['obs-1171-c2',6],
 ['obs-1223-c0',9],['obs-1223-c1',16]
].flatMap(([id,n])=>Array.from({length:n},(_,i)=>
 './original/OBS/embedded/'+id+'-'+String(i).padStart(3,'0')+'.png'));
// R14: on a cold offline PWA install the native battle animation must not
// silently fetch unavailable slot-20/slot-12 PNGs after the UI loads.
// Explicit source paths are archived SHA-verifiable frames, not generated art.
const BATTLE_D6_OFFLINE=[
 ...Array.from({length:10},(_,i)=>'./original/OBS/ui/1171-'+String(i+18).padStart(3,'0')+'.png'),
 ...Array.from({length:16},(_,i)=>'./original/OBS/dice-blocks/obs-1171-b2-'+String(i).padStart(3,'0')+'.png'),
 ...Array.from({length:6},(_,i)=>'./original/OBS/ui/1171-'+String(i).padStart(3,'0')+'.png')
];
// R16 cold-offline original native CHR attack FX; only the 9 visually
// reviewed source OBS members are used by the live renderer. Their 129
// exact frames were recovered from the SHA1-verified historical installer
// and independently SHA256 audited in PRs #782/#784. Other 27 members
// remain source data until their original action roles are established.
const NATIVE_DUEL_FX_OFFLINE=[
 ['1096',3],['1097',5],['1098',7],['1099',12],
 ['1101',5],['1102',5],['1112',31],['1114',29],['1118',32]
].flatMap(([id,n])=>Array.from({length:n},(_,i)=>
 './original/OBS/duel-effects/obs-'+id+'-'+String(i).padStart(3,'0')+'.png'));
// R16 real cold-offline duel opponents are CHR 0042/0045, mapped by
// original CardData CHR+260 to OBS.pak members 1026/1029. Without their
// own recovered 37-frame body sprites, effects may play but these actors
// downgrade to portrait fallbacks when the network is disconnected.
// Preserve all verified source frames; never borrow another CHR body.
const NATIVE_DUEL_ACTORS_OFFLINE=['1026','1029'].flatMap(id=>
 Array.from({length:37},(_,i)=>
  './original/OBS/referenced/obs-'+id+'-'+String(i).padStart(3,'0')+'.png'));
const CORE=['./','./mobile-original-fit.js','./mobile-landscape-fit.css','./dice-turn-clarity.css','./chat-room-map-usable.css','./index.html','./app-version.json','./pwa-runtime.js','./manifest.webmanifest','./icon.svg','./game.js','./style.css','./world-perspective.css','./original-tiles.css','./original.css','./lobby.css','./game-authentic.css','./network.css','./network.js','./original-shell-accurate.css','./mainframe-native-toolbar.css','./original/MainFrame/toolbarbtn.png','./original/MainFrame/pannel.png','./shop-native.js','./cardshop-native-controls.css','./cardshop-original-2003.css','./cardshop-native-controls.js','./shop-era-2004.js','./shop-era-2004.css','./original/CardShop/cardshopbutton.png','./dice-native-stage.js','./dice-native-stage.css','./dice-native-map-buttons.css','./dice-native-map-buttons.js','./dice-native-room-buttons.js','./dice-native-room-buttons.css','./dice-native-room-chessmen.js','./dice-native-room-chessmen.css','./original/Room/roombutton.png','./original/Map/mapbutton.png','./original/Map/maplist.png','./town-native-room-hotspots.css','./native-chattown-scale.css','./knighttown-native.js','./knighttown-native.css','./original/KnightTown/knightback.png','./original/KnightTown/sea01.png','./original/KnightTown/sea02.png','./original/KnightTown/sea03.png','./original/KnightTown/snow01.png','./original/KnightTown/plain01.png','./original/KnightTown/plain02.png','./original-chat-input.css','./chatroom-native-exit.css','./chatroom-native-exit.js','./chatroom-screen.css','./chatroom-screen.js','./dice-native-player-portraits.css','./original/IMG/avatarback.png','./dice-native-chessmen-hud.css','./dice-original-selector.css','./original/SourceSPRExtra/selector-00.png','./original/SourceSPRExtra/selector-01.png','./original/SourceSPRExtra/selector-06.png','./dice-original-chessman-stats.css','./dice-native-menu-chrome.css','./dice-native-dialog-event.css','./original/IMG/dialog.png','./original/IMG/eventmsgbox.png','./original/IMG/menu.png','./original/MainFrame/toolbarbtn.png','./board-camera.js','./dice-dmp-camera-controls.css','./dice-source-dmp-terrain-explorer.js','./dice-source-dmp-terrain-explorer.css','./dice-native-tis-clean.css','./dice-native-battle-podium.css','./dice-native-battle-dice.css','./dice-native-battle-source-spr.css','./dice-original-battle-unobstructed.css','./dice-2004-full-frame.css','./dice-source-roll.css','./dice-source-roll.js','./dice-source-native-ui.css','./dice-source-native-chat-scroll.js','./original/IMG/okcancelbut.png','./original/IMG/scrollbutton.png','./original/IMG/stats.png','./dice-fall.js','./battle-dice-roll.js','./battle-dice-roll.css','./original/OBS/dice-blocks/manifest.js','./dice-fall.css','./original/OBS/obs23-actors/manifest.js','./original/OBS/referenced/chr-bodies-manifest.js','./chr-body-source-map.js','./native-card-action-sequences.js','./original/OBS/duel-effects/manifest.js','./native-duel-effects.js','./native-duel-effects.css','./genesis-chessman-actors.js','./registry-native-chroma.js','./genesis-chessman-actors.css','./original/IMG/selector.png','./original/card-face-map.js','./original/CardData/chm_12.png','./original/CardData/chm_33.png','./original/CardData/chm_8.png','./chatroom-native-panels.css','./chattown-native-frame.css','./chatroom-native-2004-frame.css','./chatroom-native-ringbtn.css','./chatroom-native-scrollbar.css','./chatroom-native-scrollbar.js','./original/ChatRoom/scrollbar.png','./original/ChatRoom/ringbtn.png','./chatroom-native-panels.js','./chattown-native-frame.js','./chatroom-native-owner-dialog.js','./chatroom-native-owner-dialog.css','./registry-native-avatar-dialog.js','./registry-native-avatar-dialog.css','./original/Registry/avatardialog1.png','./original/Registry/avatardialog2.png','./original/Registry/avatardialog3.png','./chatroom-native-expressions.js','./chatroom-native-expressions.css','./original/ChatRoom/expdialogbtn.png','./original/ChatRoom/ownerdialog.png','./original/ChatRoom/talkbox.png','./original/ChatRoom/exitbtn.png','./original-world-notice.css','./original/WorldMap/notice.png','./original/ChatRoom/chatbaredit.png','./original/Region/1234.png','./original/Region/regionback.png','./original/Map/mapback.png','./original/Room/roomback.png','./original/MainFrame/title.png','./original/MainFrame/borderbtn.png','./original/CardShop/cardshopback.png','./central-client.js','./world-map.js','./world-social.css','./world-map-source-moon.css','./chat-room-domain.js','./social-chat.js','./lobby-ui.js','./original/maps.js','./original/tiles.js','./original/chessmen.js','./original/market-price-snapshots.js','./original/Gif/d1lobby.png','./original/Gif/d1waitroom.png','./original/WorldMap/worldmapback.png','./original/CardShop/cardshopback.png','./original/IMG/bgtile.png','./dice-native-client-frame.css','./dice-native-minimap-navigation.css','./dice-native-client-frame.js','./original/IMG/chatwnd.png','./original/IMG/abilitybar.png','./original/IMG/topbar.png','./original/IMG/minimap.png','./original/WorldMap/mainstreet.png','./original/WorldMap/knights.png','./original/WorldMap/northchatrgn.png','./original/WorldMap/southchatrgn.png','./original/WorldMap/dice.png','./original/WorldMap/m4leaf.png','./original/ChatTown/northback.png','./original/ChatTown/southback.png','./original/ChatTown/plainbtn.png','./original/ChatTown/seabtn.png','./original/ChatTown/snowbtn.png','./original/ChatRoom/room0.png','./original/ChatRoom/room1.png','./original/ChatRoom/room2.png','./original/ChatRoom/room3.png','./original/ChatRoom/room4.png','./original/ChatRoom/room5.png','./original/ChatRoom/room3t.png','./original/ChatRoom/room4t.png','./original/ChatRoom/room5t.png','./original/Registry/sava00.png','./original/Registry/sava82.png','./original/Registry/sava06.png','./original/Registry/sava01.png','./original/Registry/sava85.png','./original/Registry/sava02.png','./original/Registry/sava84.png','./original/Registry/sava04.png','./original/Registry/sava03.png','./original/Registry/sava83.png','./original/Registry/sava05.png','./original/Registry/sava86.png','./mainframe-native-snapshot.js','./mainframe-native-snapshot.css','./original/MainFrame/snaplogo.png','./original/MainFrame/snapnumber.png','./original/MainFrame/wallpaper.png','./dice-native-tis-depth.css','./dice-native-tis-orientation.css','./dice-ai-autoplay.css','./dice-native-pawn-dmp-depth.css','./dice-native-tis-alpha.js'].concat(
 NATIVE_TIS_FILES.map(name=>'./original/Tiles/'+name+'.png')
).concat(['./original/OBS/animation-manifest.js','./original/OBS/animation-extra.js','./original/OBS/ui/manifest.js','./dice-original-obs.css','./dice-native-battle-source-spr.css','./dice-native-source-events.js','./dice-native-minipanel-spr.js','./dice-native-minipanel-spr.css','./dice-original-ability-spr.js','./dice-original-ability-spr.css','./dice-native-source-events.css',
 './dice-source-tile-pitch.css','./dice-d4-source-fallback.css',
 './dice-source-chessman-battle.css',
 ...['1042-00','1042-01','1042-02','1042-03','1042-10','1042-18','1042-25','1042-30',
 '1045-00','1045-01','1045-02','1045-10','1045-18'].map(id=>'./original/OBS/'+id+'.png')]).concat(NATIVE_OBS_BULK_FILES.map(id=>'./original/OBS/bulk/'+id+'.png')).concat(NATIVE_OBS_FRONT_FILES.map(id=>'./original/OBS/front-reviewed/'+id+'.png')).concat(['00','01','02','03','04','05','06','07','10','18','25'].map(i=>'./original/OBS/d6-colorkey-corrected/1171-'+i+'.png')).concat(ORIGINAL_SOURCE_SPR_FILES.map(id=>'./original/SourceSPR/'+id+'.png'))
 .concat(['./original/SourceSPRExtra/manifest.json',
  './original/SourceSPRExtra/winBattle-00.png',
  './original/SourceSPRExtra/winBattle-01.png',
  './original/SourceSPRExtra/winAbility-00.png',
  './original/SourceSPRExtra/winAbility-01.png',
  './original/SourceSPRExtra/winAbility-02.png',
  './original/SourceSPRExtra/winAbility-03.png',
  './original/SourceSPRExtra/winAbility-04.png',
  './original/SourceSPRExtra/winAbility-05.png',
  './original/SourceSPRExtra/winJail-00.png','./original/SourceSPRExtra/winDoa-00.png','./original/SourceSPRExtra/minipanel-00.png','./original/SourceSPRExtra/minipanel-01.png','./original/SourceSPRExtra/minipanel-02.png','./original/SourceSPRExtra/minipanel-03.png',
  './original/SourceSPRExtra/winResult-00.png']).concat(
 Array.from({length:22},(_,i)=>'./original/OBS/ui/1223-'+String(i).padStart(3,'0')+'.png')).concat(
 ['./original/OBS/action-full/manifest.js',...['1040','1046','1078'].flatMap(stem=>
  Array.from({length:37},(_,i)=>'./original/OBS/action-full/'+stem+'-'+String(i).padStart(2,'0')+'.png'))])
 .concat(['./original/OBS/action-full-ext/manifest.js',
  ...['1042','1045'].flatMap(stem=>Array.from({length:37},(_,i)=>
   './original/OBS/action-full-ext/'+stem+'-'+String(i).padStart(2,'0')+'.png'))]).concat(['./original/OBS/embedded/dice-selected.js']).concat(EMBEDDED_DIE_OFFLINE).concat(BATTLE_D6_OFFLINE).concat(NATIVE_DUEL_FX_OFFLINE).concat(NATIVE_DUEL_ACTORS_OFFLINE);
self.addEventListener('install',event=>{
 event.waitUntil(caches.open(REVISION).then(async cache=>{
   const requests=CORE.map(path=>new Request(new URL(path,self.registration.scope),{cache:'reload'}));
   await Promise.allSettled(requests.map(request=>cache.add(request)));
   await self.skipWaiting();
 }));
});
self.addEventListener('activate',event=>{
 event.waitUntil((async()=>{
   const keys=await caches.keys();await Promise.all(keys.filter(k=>k.startsWith('4leaf-revival-pwa-')&&k!==REVISION).map(k=>caches.delete(k)));
   await self.clients.claim();
 })());
});
self.addEventListener('fetch',event=>{
 const request=event.request;
 if(request.method!=='GET'||new URL(request.url).origin!==self.location.origin)return;
 if(request.mode==='navigate'){
   event.respondWith(fetch(request).then(async response=>{
     if(response.ok)(await caches.open(REVISION)).put(request,response.clone());
     return response;
   }).catch(async()=>await caches.match(request)||await caches.match(new URL('./',self.registration.scope))||Response.error()));
   return;
 }
 // During a restoration rollout, old cache-first JS/CSS silently keeps
 // broken dice handlers and tile CSS alive after a successful Pages deploy.
 // Fetch executable/style updates first while online; retain offline cache.
 const url=new URL(request.url);
 // Match actual executable/style paths. The previous /\\\\./ expression
 // accidentally matched a backslash, NEVER .js/.css; it silently kept
 // the old cache-first dice handlers after a successful deployment.
 const scopePath=new URL('./',self.registration.scope).pathname;
 if(url.pathname.startsWith(scopePath)&&
   (url.pathname.endsWith('.js')||url.pathname.endsWith('.css'))){
  event.respondWith(fetch(request,{cache:'no-cache'}).then(async response=>{
   if(response.ok&&response.type==='basic'){
    const cache=await caches.open(REVISION);
    await cache.put(request,response.clone());
   }
   return response;
  }).catch(async()=>await caches.match(request)||Response.error()));
  return;
 }
 event.respondWith(caches.match(request).then(cached=>{
   const refresh=fetch(request).then(async response=>{
     if(response.ok&&response.type==='basic'&&new URL(request.url).pathname.includes('/apps/4leaf/rog/')){
       const cache=await caches.open(REVISION);cache.put(request,response.clone());
     }
     return response;
   }).catch(()=>cached||Response.error());
   return cached||refresh;
 }));
});