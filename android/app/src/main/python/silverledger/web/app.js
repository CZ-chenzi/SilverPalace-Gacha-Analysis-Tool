/* 破幕观测站 · 本地离线前端。无第三方依赖、无远程字体或脚本。 */
"use strict";

const ICON_PATHS = {
  overview: '<rect x="3" y="3" width="7.5" height="7.5" rx="1.8"/><rect x="13.5" y="3" width="7.5" height="7.5" rx="1.8"/><rect x="3" y="13.5" width="7.5" height="7.5" rx="1.8"/><rect x="13.5" y="13.5" width="7.5" height="7.5" rx="1.8"/>',
  history: '<path d="M8 6h13M8 12h13M8 18h13"/><circle cx="3.7" cy="6" r=".9" fill="currentColor" stroke="none"/><circle cx="3.7" cy="12" r=".9" fill="currentColor" stroke="none"/><circle cx="3.7" cy="18" r=".9" fill="currentColor" stroke="none"/>',
  import: '<path d="M12 3v12m0 0 4-4m-4 4-4-4M4 17v2a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2v-2"/>',
  shield: '<path d="M12 3 4.5 6v5.2c0 4.5 3.1 8.2 7.5 9.8 4.4-1.6 7.5-5.3 7.5-9.8V6L12 3Z"/><path d="m8.3 11.8 2.5 2.5 4.9-5"/>',
  gem: '<path d="m12 3 7 6-7 12L5 9l7-6Z"/><path d="M5 9h14M9 9l3-6 3 6-3 12-3-12Z"/>',
  info: '<circle cx="12" cy="12" r="9"/><path d="M12 10.8v5M12 7.6h.01"/>',
  check: '<circle cx="12" cy="12" r="9"/><path d="m8 12.2 2.6 2.7 5.4-5.5"/>',
  warning: '<path d="M10.3 3.7 2.5 17.2a2 2 0 0 0 1.7 3h15.6a2 2 0 0 0 1.7-3L13.7 3.7a2 2 0 0 0-3.4 0Z"/><path d="M12 9v4.5M12 17h.01"/>',
  download: '<path d="M12 3v12m0 0 4-4m-4 4-4-4M4 19h16"/>',
  trash: '<path d="M4 7h16M9 7V4h6v3M7 7l1 13h8l1-13M10 11v6M14 11v6"/>',
  folder: '<path d="M3 7a2 2 0 0 1 2-2h5l2 2h7a2 2 0 0 1 2 2v8a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2Z"/>',
  refresh: '<path d="M20 11a8 8 0 0 0-14.5-4M4 5v4h4M4 13a8 8 0 0 0 14.5 4M20 19v-4h-4"/>',
  link: '<path d="M10 13a5 5 0 0 0 7.1.1l2-2a5 5 0 0 0-7.1-7.1l-1.1 1.1M14 11a5 5 0 0 0-7.1-.1l-2 2A5 5 0 0 0 12 20l1.1-1.1"/>',
  file: '<path d="M14 3H6v18h12V7l-4-4Z"/><path d="M14 3v4h4M9 12h6M9 16h6"/>',
  role: '<circle cx="12" cy="8" r="4"/><path d="M4.5 21a7.5 7.5 0 0 1 15 0"/>',
  heart: '<path d="M20.84 4.61a5.5 5.5 0 0 0-7.78 0L12 5.67l-1.06-1.06a5.5 5.5 0 0 0-7.78 7.78l1.06 1.06L12 21.23l7.78-7.78 1.06-1.06a5.5 5.5 0 0 0 0-7.78Z"/>',
  arrowRight: '<path d="M4 12h16m0 0-6-6m6 6-6 6"/>',
  paste: '<path d="M9 4h6v3H9zM7 5H5a2 2 0 0 0-2 2v12a2 2 0 0 0 2 2h14a2 2 0 0 0 2-2V7a2 2 0 0 0-2-2h-2"/><path d="M8 12h8M8 16h5"/>',
  news: '<rect x="3" y="5" width="18" height="16" rx="2"/><path d="M16 3v4M8 3v4M3 10h18"/><path d="M8 14h3M8 17h6"/>',
  star: '<path d="m12 3 2.8 5.7 6.3.9-4.6 4.5 1.1 6.3L12 17.4l-5.6 3 1.1-6.3-4.6-4.5 6.3-.9L12 3Z"/>',
  expand: '<path d="M8 3H3v5M16 3h5v5M8 21H3v-5M16 21h5v-5"/>',
  close: '<path d="m6 6 12 12M18 6 6 18"/>',
  external: '<path d="M7 17 17 7M8 7h9v9"/>',
};

function icon(name, cls) {
  return `<svg${cls ? ` class="${cls}"` : ""} viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${ICON_PATHS[name] || ""}</svg>`;
}

const NEWS_ITEMS = [
  {
    src: "/assets/news/version-1.webp",
    width: 1920,
    height: 1200,
    title: "版本活动日历 · 一",
    summary: "限时剧目、限时独白与搭档首演排期",
    alt: "《白银之城》版本活动日历（一），按 12/14、01/04、01/25 三段时间列出焚尽灰姑娘与旧愿与新雪的限时剧目、限时独白、搭档首演及固定排期。",
  },
  {
    src: "/assets/news/version-2.webp",
    width: 1920,
    height: 1296,
    title: "版本活动日历 · 二",
    summary: "剧情任务、限时活动与常驻玩法一览",
    alt: "《白银之城》版本活动日历（二），列出焚尽灰姑娘、爱与凋零等剧情任务，以及限时活动、常驻玩法和常驻活动。",
  },
];

/* 五星图鉴。资源文件名没有物品类型，按游戏内名称分为五星角色与五星动机。 */
const FIVE_STAR_COLLECTION = {
  characters: ["库拉蒂", "摩戈", "汀思黎", "灰姑娘", "红蔷薇", "雷可司", "馨西亚二世"],
  weapons: [
    "午间梦之谜", "小红帽之谜", "小美人鱼之谜", "小飞侠之谜", "灰姑娘之谜",
    "爱与死之谜", "白雪公主之谜", "睡美人之谜", "石中流火之谜", "秩序与罚之谜",
    "血洗礼之谜", "镜中你我之谜", "隐密齿轮之谜", "骑士精神之谜",
  ],
};

/* 五星动机的身份、主属性与简介。简介文字取自 graynote.cn「动机档案」（https://www.graynote.cn/motives/），版权归原权利人所有。 */
const FIVE_STAR_MOTIVE_DETAILS = {
  "午间梦之谜": {
    "identity": "证人",
    "mainStat": "提升绝技准备效率",
    "description": "做了有关姐姐的梦。公爵叔叔说，是权力的美梦。伯爵阿姨说，是亲情的美梦。\n姐姐身旁有侍从，侍从挟持她的手臂；姐姐身上有披风，披风围困她的脖子。\n馨西亚号令玩具兵团，招募不会背叛的骑士，营救梦里的姐姐……这时梦醒了。原来姐姐是现实的入口。\n\n升格后\n参加了首次芭蕾演出的午宴。侯爵姑姑指导舞姿：别学你妈妈。男爵伯伯拿来新衣：多担待我们家。\n假装收下，多哄一下大人，馨西亚完美应对。提球、长棍面包！\n她带着伙伴逃走，去大世界，去敲响蓝紫色屋顶的房子的窗户。那里是梦的门扉。"
  },
  "小红帽之谜": {
    "identity": "凶手",
    "mainStat": "攻击力",
    "description": "“她穿着一身红衣踏入森林，像在暗处突然燃起一团鲜艳的火。\n青草覆盖的小路明明暗暗，而她哼着歌，头也不回地大踏步向前。\n她不曾注意，在树丛深处，层叠交错的枝干背后，巨大的狼影在徘徊……长久地，长久地凝视着她的身影。”\n\n升格后\n“奶奶的嘴巴为什么这么大？\n她靠近床榻，有点犹豫地向老人伸出手。可是指尖触及的，不是干瘪松弛的肌肤，而是粗糙温热的兽毛。\n被褥被利爪勾破，衣物自接线处崩裂……有东西正粗暴地撕开名为祖母的伪装，露出真正的獠牙……”\n──你必须先拥有暴力，才能握紧王权。"
  },
  "小美人鱼之谜": {
    "identity": "亡者",
    "mainStat": "提升绝技准备效率",
    "description": "“他下沉的时候，她恰从海底上浮，远远就瞥见他的身影──优雅，苍白，如同落入海底的月亮。\n几乎没有犹豫地，她环抱住他，把自己变成一艘没有帆的船，载着这个她全然陌生的人，朝岸边那一线微弱的灯火游去。\n此后的每一个夜晚，她都梦见了月光。”\n\n升格后\n“海浪般卷曲起伏的长发，将她裹入同样汹涌跌宕的命运。\n珊瑚与鲛绡，歌喉与鱼尾，她抛下一切浮上海面，只为了奔赴注定无望的爱情。\n最终珠泪散尽，匕首坠入深海，她的世界坍塌成一片即将消散的泡沫。”\n──这次，我会将泡沫重塑成人。"
  },
  "小飞侠之谜": {
    "identity": "英雄",
    "mainStat": "攻击力",
    "description": "“宁静的夜晚，月光将一切都蒙上一层银白的薄纱。\n那个男孩正是在这样的氛围中出现的，带着柔光，带着秘密，带着她一直相信却从未亲眼目睹的一切奇迹。\n一起走吧，乘着今夜最清凉的微风，去往那个无忧无虑的梦幻之地……”\n\n升格后\n“牵住他的手时，她以为自己会坠落，结果是世界先掉了下去。\n屋顶变作灰蓝的方块，街道缩成一条棉线，风把她的睡裙吹成一面小小的帆……就像在星海里远航！\n到了，他放缓飞行的速度。就在正前方，她看到了这个世界上最瑰丽迷人的岛屿。”\n──继续飞吧，不要落地。"
  },
  "灰姑娘之谜": {
    "identity": "护卫",
    "mainStat": "攻击力",
    "description": "“多实用的旧围裙！可以在柴火灶旁，可以在洗衣池边，也可以被言语与责令揉皱摊平。\n她永远穿着那身灰扑扑的旧围裙，直到它变成华丽的礼裙，在舞池里旋转，在他人眼中熠熠生辉……\n时间到了，一切都归于空寂，仿佛只是场飘忽的幻梦。”\n\n升格后\n“十二点的钟声不断地敲响着，像在她耳畔反复催促：快点，再快点，留给离开的时间不多了！\n来不及道别，她提起裙摆便从舞池离开，在华丽繁复的王宫里飞奔。\n转过长廊，踏过阶梯……最终脚下一绊，一只晶莹的鞋便替她的心留在这里，静候着王子将它温柔捧起。”\n──嗯，正适合童话的开篇。"
  },
  "爱与死之谜": {
    "identity": "亡者",
    "mainStat": "提升绝技准备效率",
    "description": "那乌鸦说，一如既往，你须独自面对死亡。\n那坟墓唱，永不复还，请把一切献予现在。\n无名的墓碑坟冢空空，等候迟归之人──这是哪里？\n林中的女巫立下预言，白昼杀死黑夜──那是何时？\n而爱是种自私的三重伟大，以理智以心神──谁能区分？\n\n升格后\n衔来生，衔来死，衔来旧日的新衣。\n你所怀想的并不曾陨灭，只是蒙受过一场海变。\n一切均已消亡，向我俯下身来，天堂和地狱都予你自由。\n庄严的、肃穆的、悲哀的、\n古老的、丰沛的、无尽的，\n平原的塔如此追颂我们。\n我将闭上我世俗的双眼，从此不惧苹果，不畏洪水。"
  },
  "白雪公主之谜": {
    "identity": "救星",
    "mainStat": "提升绝技准备效率",
    "description": "“魔镜啊魔镜，谁是这世界上最美的女人？盛装的皇后在等待，等待魔镜中一如既往显露出自己的脸庞……\n但她失望了。这一次，一个陌生的年轻女孩浮现在镜面，她的皮肤比雪更白，她的双眼比晨星更亮……\n烈焰，滔天的妒火从皇后心中一路烧灼到镜面，几乎要将女孩的面容悉数吞噬。”\n\n升格后\n“她最终还是接过了那个苹果。\n它是多么诱人啊，果皮鲜红、叶片完整，连轮廓都是完美对称的弧线……她甚至没有真正靠近，就已闻到了果味的甜香。\n吃下它吧，吞下这蓄谋已久的恶果，倒向那早已注定的宿命。”\n──果核中，还有另一层世界。"
  },
  "睡美人之谜": {
    "identity": "证人",
    "mainStat": "提升绝技准备效率",
    "description": "“她降生于这座宫殿最华美的房间，柔软白净得像是陷在天鹅绒里的珍珠。\n就在那张小小的纱床前，仙女们依次俯身、赐福……\n第一位赐她绝世的美貌，第二位赐她空灵的歌喉，第三位却迟迟不肯开口，仿佛在等命运的露珠自尖端坠落。”\n\n升格后\n“今夜万物静谧，她于繁花缠绕间，沉入一场无法醒来的绮梦。\n梦里世事流转，十六年的光阴悉数交错，无数记忆与悲欢在此刻重叠，倒映出她的轮廓。\n故事仿佛又回到最初的起点，她诞生当日，祝福与诅咒同时落下的瞬间。”\n──如此重复性的命运……正是城市的缩影。"
  },
  "石中流火之谜": {
    "identity": "凶手",
    "mainStat": "暴击率",
    "description": "伪装带来的压力、幸存下来的愧疚，以及走错一步的懊悔……被恨意灼烧的心，转为无言的石头。举起枪与剑，乘上报废的马儿，把不灭的躯体投入岩浆，忍受灼热和疼痛。\n石头中尚存知识的种子，山火后春草还会勃发。再多裂一道痕，光明从那里洒下。\n\n升格后\n在尚且温馨的夜谈中，她想像过自己的可能性：学生，甚至科学家；投身于理论，或凭借想像畅游。遇见心上人，或交到很多朋友；度过平凡的每一日，或是构建伟大？\n流火掠过石头地，灰烬成为芽苗的养料。下一个春天，未来会破土而出，唯有龟裂的大地，承载过去的影子。"
  },
  "秩序与罚之谜": {
    "identity": "英雄",
    "mainStat": "谐振暴击",
    "description": "第一道命令是，找到警队中的不法之徒。课本上的规矩变为现实时总会扭曲，而嗅觉敏锐的搭档，也无法辨别说谎之人。\n偷懒的警员是心怀不轨？离开的警员又带走了什么证据？复杂的交锋软化秩序的边界，像雨水模糊城市。\n但他的意志仍在坚持。在尚能掌握的方寸间，他会维护不可撼动的秩序。\n\n升格后\n雨滴打湿他的制服，线索牵动他的思绪。\n不法份子接受审判，内部敌人被揪出队伍。在风云翻覆的大局中，他也曾产生过迷惘。执秩序之刃劈开泥泞，破局关键始终在他手中，唯那股不可阻挡的执着而已。\n握紧正义的扳机，将一切罪恶终结在这雨夜吧。不必等待天晴。"
  },
  "血洗礼之谜": {
    "identity": "救星",
    "mainStat": "攻击力",
    "description": "绯落拉家族成员的裙装颜色有层级之分。儿童是白色，少女是粉色，成年则是红色。\n仅有核心成员才会知道的秘密是：红色的背面还有黑色。黑色代表罪孽，是干涸血液的颜色。\n为那一天，红蔷薇受洗、整备。\n\n升格后\n她曾在雨夜的街角长久静候，也曾在满地狼藉中优雅地擦净指尖……现在，她从容地站在舞厅璀璨的灯光里，浅笑着邀你共舞。\n旋转吧，盛放吧，把千万个明天都抛却吧……至少今夜，我们还有这一支舞。"
  },
  "镜中你我之谜": {
    "identity": "英雄",
    "mainStat": "攻击力",
    "description": "侦探与血亲的配合可谓天衣无缝，用眼神与手势交换情报，跷课、冒险、侦探游戏。\n原以为用血缘牵起的信任能够永远持续，直到某日只能在镜中见到对方的面貌。\n镜子的这头与那头，互为助手、互为侦探、互为因果。\n\n升格后\n搭档的位置就此悬置，身旁却处处留有痕迹：涩味的茶、双人合影、镜中的面貌。\n思维深处的碎片熠熠生辉，对称的话语如信标一般闪烁。是啊，你当然还未逝去。\n命运的此方与彼方：一问一答，一生一死，一明一暗。"
  },
  "隐密齿轮之谜": {
    "identity": "护卫",
    "mainStat": "破势伤害",
    "description": "图纸益发精密，要求益发严格。每一次转动都分毫不差，每一次咬合都严丝合缝。必须成为天才，为那远大前程。\n一阵风吹乱树梢，推开了窗，越过围墙，奔向广阔的无序。\n她的心怦然跳动：“如果齿轮偏离，最终会去向何处？”\n\n升格后\n白色将来路与前路一同覆去，茫然与萌芽一起在少女心中生根：落下的雪会飘往哪一片天空，无依的雀会筑巢于哪一棵树？在严寒中前行的人啊，该如何去往下一个春天？"
  },
  "骑士精神之谜": {
    "identity": "护卫",
    "mainStat": "生命值",
    "description": "史诗中流传的骑士精神渐渐淡薄，飞艇事件后的骑士名望也遭受怀疑。\n拯救弱小者，那会对谁不公？忠诚于贵族，那人民又如何？那位兔耳朵的骑士，处理目之所及之处的险情，解决臂膀能挡住的危机，做出不违背本心之事。\n心性单纯……竟然也是优势。身居高位的少女说：让她成为骑士精神的代表吧，直到我们再度相信诚实、善良、勇敢的美德。\n\n升格后\n罪孽、恋情、荣耀……不不，是苹果、草莓、金雀花！它们原本是什么就是什么，兔子骑士可不会辨别隐喻。\n但若只身投入王室的漩涡，她恐怕无法识别阴谋的暗流。身为潮汐骑士中最纯净的水滴，她还需要更多指点。\n头顶礼帽的引领者，向她讲出四叶草的含意后，她开始产生好奇：那些常见事物背后的故事。"
  }
};

const state = {
  boot: null,
  selected: "",
  view: "overview",
  poolTab: "",
  catalogTab: "characters",
  fatal: null,
  busy: false,
  history: freshHistory(),
  clipboard: null,
  clipboardSignature: "",
  clipboardTimer: null,
  clipboardSeq: 0,
  mobile: /^\/m(?:\/|$)/.test(window.location.pathname),
  standalone: Boolean(window.PomuNative && typeof window.PomuNative.exportLedger === "function"),
  mobileAccess: null,
  mobileAccessError: null,
  newsPreview: null,
  motivePreview: null,
  analysisOpen: false,
  updateChecking: false,
  updateSaving: false,
  updateBannerDismissedVersion: "",
  captureAvailable: Boolean(window.PomuNative
    && typeof window.PomuNative.captureState === "function"
    && typeof window.PomuNative.consumeCapturedText === "function"
    && typeof window.PomuNative.chooseCaptureApp === "function"
    && typeof window.PomuNative.stopCapture === "function"),
  capture: { active: false, starting: false, label: "", pendingId: 0, lastError: "" },
  captureTimer: null,
};
let historyRequestSeq = 0;
let clipboardInFlight = false;
let capturePollInFlight = false;
let captureRenderKey = "";
let newsLightboxReturnFocus = null;
let motiveLightboxReturnFocus = null;
const DIRECT_CONSENT_KEY = "silver-ledger-direct-consent-v1";

function freshHistory() {
  return { scope: "gold", pool: "", offset: 0, limit: 50, items: [], total: 0, banners: [], loading: false, error: null };
}
function resetHistory() {
  historyRequestSeq += 1;
  state.history = freshHistory();
}

const esc = (value) => String(value ?? "").replace(/[&<>"']/g, (ch) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[ch]));
const intFmt = new Intl.NumberFormat("zh-CN");
const int = (value) => intFmt.format(Number(value || 0));
const isNum = (value) => typeof value === "number" && Number.isFinite(value);
const fixed = (value, digits = 1) => isNum(value) ? value.toFixed(digits).replace(/\.?0+$/, (m) => m.includes(".") ? "" : m) : "—";
const rate = (value) => isNum(value) ? `${Number(value.toFixed(2))}%` : "—";
const dateShort = (value) => String(value || "").slice(5, 10).replace("-", ".");
const timeShort = (value) => String(value || "").slice(5, 16).replace("-", ".");
const timeFull = (value) => String(value || "").slice(0, 16);
function localStamp(value) {
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return String(value || "").slice(0, 16).replace("T", " ");
  const pad = (n) => String(n).padStart(2, "0");
  return `${date.getFullYear()}-${pad(date.getMonth() + 1)}-${pad(date.getDate())} ${pad(date.getHours())}:${pad(date.getMinutes())}`;
}

/* ---------- 页面外壳 ---------- */
function topbar(view) {
  const boot = state.boot || {};
  const accounts = boot.accounts || [];
  const active = boot.selected_account;
  const item = (key, label, iconName) => `<button type="button" class="nav-item${view === key ? " active" : ""}" data-view="${key}"${view === key ? ' aria-current="page"' : ""}>${icon(iconName)}<span>${label}</span></button>`;
  const options = accounts.length
    ? accounts.map((a) => `<option value="${esc(a.account_key)}"${a.account_key === state.selected ? " selected" : ""}>${esc(a.label)}</option>`).join("")
    : '<option value="">尚无记录</option>';
  const action = view === "import" && !state.mobile && boot.direct?.ready
    ? `<button type="button" class="btn btn-gold btn-sm" data-action="import-direct">${icon("download")}一键读取</button>`
    : "";
  return `<header class="site-header">
    <div class="header-inner">
      <button type="button" class="brand" data-view="overview" aria-label="返回数据总览"><span class="brand-name">破幕观测站</span></button>
      <nav class="main-nav" aria-label="主导航">${item("overview", "数据总览", "overview")}${item("history", "抽卡记录", "history")}${item("catalog", "五星图鉴", "star")}${item("import", "导入数据", "import")}${item("news", "游戏资讯", "news")}${item("about", "关于", "info")}</nav>
      <div class="header-tools">
        <label class="account-label" for="account-select">当前账簿</label>
        <select id="account-select" class="account-select" aria-label="切换账簿"${accounts.length ? "" : " disabled"}>${options}</select>
        ${action}
      </div>
    </div>
  </header>`;
}

function mainContent() {
  const boot = state.boot;
  const active = boot.selected_account;
  if (state.view === "catalog") return fiveStarView();
  if (state.view === "news") return newsView();
  if (state.view === "about") return aboutView();
  if (state.view === "import") return state.mobile ? mobileImportView() : importView();
  if (!active || !boot.analytics) return onboardingView();
  if (state.view === "history") return historyView();
  return overviewView();
}

function render() {
  const app = document.getElementById("app");
  document.documentElement.classList.toggle("is-mobile", state.mobile);
  stopClipboardPolling();
  if (state.fatal) {
    app.innerHTML = `<main class="main"><div class="container"><section class="card fatal-box"><h1>页面无法加载</h1><p>${esc(state.fatal.message || "无法读取本地数据。")}</p><p class="fatal-hint">${esc(state.fatal.hint || "请确认破幕观测站仍在运行，然后重试。")}</p><button type="button" class="btn btn-gold" data-action="reload-app">${icon("refresh")}重新加载</button></section></div></main>`;
    return;
  }
  if (!state.boot) return;
  app.innerHTML = `${topbar(state.view)}<main class="main"><div class="container">${updateBannerHtml()}${mainContent()}</div></main><input id="ledger-import-file" type="file" accept=".csv,.json,text/csv,application/json" hidden>`;
  if (!state.mobile) syncClipboardPolling();
}

/* ---------- 游戏资讯与关于 ---------- */
function gameVersionLabel() {
  const boot = state.boot || {};
  return [boot.game_version || "", boot.edition || ""].filter(Boolean).join(" ");
}

function versionLabel() {
  const boot = state.boot || {};
  return [boot.version || "", boot.edition || ""].filter(Boolean).join(" ");
}

/* ---------- 自动检查更新 ---------- */
function updateSupported() {
  return Boolean(state.boot?.update) && (!state.mobile || state.standalone);
}

function updateAsset(update = state.boot?.update) {
  if (!updateSupported() || !update?.available || !update.manifest) return null;
  const platform = state.standalone ? "android" : "windows-x64";
  return update.manifest.downloads?.[platform] || null;
}

function updateCheckedLabel(update) {
  if (!update) return "";
  if (update.last_result === "error" && update.last_attempt_at) return `上次尝试：${localStamp(update.last_attempt_at)}（未成功）`;
  return update.checked_at ? `上次检查：${localStamp(update.checked_at)}` : "尚未检查";
}

function updateBannerHtml() {
  const update = state.boot?.update;
  if (state.view === "about" || !updateSupported() || !update?.available || !update.manifest) return "";
  if (!update.auto_check || state.updateBannerDismissedVersion === update.manifest.version) return "";
  return `<section class="update-banner" role="status" aria-label="更新提醒">
    <span class="update-banner-icon" aria-hidden="true">${icon("download")}</span>
    <div class="update-banner-copy"><strong>发现新版本 ${esc(update.manifest.version)}</strong><span>当前版本 ${esc(update.current_version || "")}，可在「关于」查看更新说明。</span></div>
    <div class="update-banner-actions">
      <button type="button" class="btn btn-gold btn-sm" data-view="about">查看更新</button>
      <button type="button" class="update-banner-later" data-action="dismiss-update-banner">稍后提醒</button>
    </div>
  </section>`;
}

function updatePanelView() {
  if (!updateSupported()) return "";
  const update = state.boot.update;
  const manifest = update.available ? update.manifest : null;
  const checking = state.updateChecking;
  const failed = update.last_result === "error" && update.error;
  let tone = "idle";
  let label = "尚未检查";
  if (checking) {
    tone = "checking";
    label = "正在检查…";
  } else if (manifest) {
    tone = "available";
    label = `发现新版本 ${manifest.version}`;
  } else if (failed) {
    tone = "error";
    label = "检查失败";
  } else if (update.last_result === "up_to_date") {
    tone = "current";
    label = "当前已是最新版本";
  }
  const notes = manifest?.notes?.length
    ? `<div class="update-notes"><span>更新内容</span><ul>${manifest.notes.map((note) => `<li>${esc(note)}</li>`).join("")}</ul></div>`
    : "";
  const message = manifest
    ? `<p class="update-message">新版本 <strong>${esc(manifest.version)}</strong> 已发布，当前版本为 ${esc(update.current_version || "")}。</p>`
    : failed
      ? `<p class="update-message update-error" role="status">${esc(update.error)}</p>`
      : update.last_result === "up_to_date"
        ? `<p class="update-message" role="status">已是最新版本 ${esc(update.current_version || "")}，无需更新。</p>`
        : `<p class="update-message" role="status">打开工具后会自动检查新版本，也可以现在手动检查。</p>`;
  const asset = updateAsset(update);
  const releaseUrl = manifest?.release_url || "";
  const links = manifest
    ? `<div class="update-links">
        ${asset ? `<a class="btn btn-gold btn-sm" href="${esc(asset.url)}" target="_blank" rel="noopener noreferrer">${icon("download")}<span>下载 ${state.standalone ? "Android 版" : "Windows 版"}</span></a>` : ""}
        ${releaseUrl ? `<a class="update-release-link" href="${esc(releaseUrl)}" target="_blank" rel="noopener noreferrer">查看发布页${icon("external")}</a>` : ""}
      </div>`
    : "";
  return `<section class="card about-update" aria-labelledby="about-update-title">
    <div class="about-update-main">
      <div class="about-update-heading">
        <div><span class="section-label">版本更新</span><h2 id="about-update-title">自动检查更新</h2></div>
        <span class="update-status update-status--${tone}" aria-live="polite">${esc(label)}</span>
      </div>
      ${message}
      ${links}
      ${notes}
      <p class="update-privacy">只读取 GitHub 上的公开发布信息，不会上传账簿、链接或抽卡记录；发现新版本只提醒，不自动下载或安装。</p>
      <p class="update-checked">${esc(updateCheckedLabel(update))}</p>
    </div>
    <div class="about-update-side">
      <button type="button" class="btn btn-outline update-check-btn" data-action="check-updates"${checking || state.updateSaving ? " disabled" : ""}>${icon("refresh", checking ? "update-spin" : "")}<span>${checking ? "正在检查…" : "检查更新"}</span></button>
      <label class="update-auto-toggle">
        <input id="update-auto-check" type="checkbox"${update.auto_check ? " checked" : ""}${state.updateSaving ? " disabled" : ""}>
        <span class="update-switch" aria-hidden="true"></span>
        <span class="update-auto-copy"><strong>自动检查更新</strong><small>每天最多一次 · 可随时关闭</small></span>
      </label>
    </div>
  </section>`;
}

async function checkUpdates(manual = false) {
  if (!updateSupported() || state.updateChecking) return;
  const before = state.boot.update;
  if (!manual && (!before?.auto_check || !before?.due)) return;
  state.updateChecking = true;
  if (state.view === "about") render();
  let response = null;
  let failure = null;
  try {
    const data = await api("/api/update/check", { method: "POST", body: JSON.stringify({ manual: Boolean(manual) }) });
    response = data.update;
    if (response) state.boot.update = response;
  } catch (error) {
    failure = error;
    state.boot.update = { ...before, last_result: "error", error: error.message || "暂时无法检查更新。", last_attempt_at: new Date().toISOString() };
  }
  state.updateChecking = false;
  render();
  if (!manual) return;
  if (failure) {
    toast("检查更新失败", "error", failure.message || "请稍后再试。");
  } else if (response?.outcome === "error") {
    toast("检查更新失败", "error", response.error || "请稍后再试。");
  } else if (response?.outcome === "available") {
    toast(`发现新版本 ${response.latest_version}`, "success", "可在本页查看更新说明并下载。");
  } else if (response?.outcome === "up_to_date") {
    toast("当前已是最新版本", "success", `正在使用 ${response.current_version || before?.current_version || ""}`);
  }
}

async function saveUpdateAuto(enabled) {
  if (!updateSupported() || state.updateSaving) return;
  state.updateSaving = true;
  if (state.view === "about") render();
  try {
    const data = await api("/api/update/settings", { method: "POST", body: JSON.stringify({ auto_check: Boolean(enabled) }) });
    if (data.update) state.boot.update = data.update;
    state.updateSaving = false;
    if (state.view === "about") render();
    toast(enabled ? "已开启自动检查更新" : "已关闭自动检查更新", "success", enabled ? "打开工具后每天最多检查一次。" : "仍可随时手动检查更新。");
    if (enabled) checkUpdates(false);
  } catch (error) {
    state.updateSaving = false;
    if (state.view === "about") render();
    toast("自动检查设置未保存", "error", error.message || "请稍后再试。");
  }
}

function newsView() {
  const version = gameVersionLabel();
  const cards = NEWS_ITEMS.map((item, index) => `<article class="news-card">
      <header class="news-card-head">
        <div class="news-card-heading">
          <span class="news-card-number" aria-hidden="true">${String(index + 1).padStart(2, "0")}</span>
          <div><h2>${esc(item.title)}</h2><p>${esc(item.summary)}</p></div>
        </div>
        <button type="button" class="news-zoom-link" data-action="open-news-image" data-news-index="${index}" aria-label="放大查看${esc(item.title)}">${icon("expand")}<span>放大查看</span></button>
      </header>
      <button type="button" class="news-poster-button" data-action="open-news-image" data-news-index="${index}" aria-label="放大查看${esc(item.title)}海报">
        <img class="news-poster" src="${item.src}" width="${item.width}" height="${item.height}" alt="${esc(item.alt)}" decoding="async"${index === 0 ? "" : ' loading="lazy"'}>
        <span class="news-poster-hint" aria-hidden="true">${icon("expand")}<span>点击放大</span></span>
      </button>
    </article>`).join("");
  return `<div class="news-view">
    <div class="page-head news-page-head">
      <div><span class="section-label">白银之城 · 版本资讯</span><h1>游戏资讯</h1><p>版本活动日历与活动排期，点击海报即可放大查看。</p></div>
      ${version ? `<span class="news-edition-badge" aria-label="当前版本 ${esc(version)}"><small>当前版本</small><strong>${esc(version)}</strong></span>` : ""}
    </div>
    <div class="news-gallery">${cards}</div>
  </div>`;
}

function aboutView() {
  const version = state.boot?.game_version || "";
  const edition = state.boot?.edition || "";
  return `<div class="about-view">
    <div class="page-head about-page-head">
      <div><span class="section-label">了解破幕观测站</span><h1>关于</h1><p>《白银之城》破幕抽卡记录的本地统计与分析工具。</p></div>
    </div>
    <div class="about-layout">
      <section class="card about-main" aria-labelledby="about-name">
        <div class="about-main-top">
          <div><span class="section-label">本地 · 离线 · 为玩家而做</span><h2 id="about-name">破幕观测站</h2></div>
        </div>
        <p class="about-lead">把每一次破幕记录下来，整理成清楚、可读的抽卡分析。</p>
        <div class="about-version-panel">
          <span class="about-version-label">版本号:</span>
          <div class="about-version-line"><strong>${esc(version)}</strong><span>${esc(edition)}</span></div>
        </div>
        <ul class="about-traits" aria-label="工具特点"><li>本地账簿</li><li>离线可用</li><li>无第三方统计</li></ul>
      </section>
      <div class="about-side">
        <section class="card about-panel about-author" aria-labelledby="about-author-title">
          <h2 class="about-panel-title" id="about-author-title">${icon("role")}<span>制作</span></h2>
          <div class="about-author-row"><img class="about-avatar" src="/author-avatar.webp" alt="作者头像" width="56" height="56" loading="lazy" decoding="async"><p class="about-author-line"><span>作者:</span><strong>cz_chenzi</strong></p></div>
        </section>
        <section class="card about-panel about-thanks" aria-labelledby="about-thanks-title">
          <h2 class="about-panel-title" id="about-thanks-title">${icon("heart")}<span>感谢</span></h2>
          <div class="about-thanks-body">
            <div class="about-thanks-person">
              <img class="about-avatar about-thanks-avatar" src="/thanks-avatar.webp" alt="感谢 狩妊 的头像" width="44" height="43" loading="lazy" decoding="async">
              <p class="about-author-line"><span>感谢:</span><strong>狩妊</strong></p>
            </div>
          </div>
        </section>
        <section class="card about-panel about-star" aria-label="支持作者">
          ${icon("star", "about-star-icon")}
          <div class="about-star-copy">
            <p>如果这个小工具刚好合用，欢迎在 GitHub 点个 Star</p>
            <a class="about-star-link" href="https://github.com/CZ-chenzi/SilverPalace-Gacha-Analysis-Tool" target="_blank" rel="noopener noreferrer">访问 GitHub 仓库${icon("external")}</a>
          </div>
        </section>
      </div>
    </div>
    ${updatePanelView()}
    <section class="about-news-entry" aria-labelledby="about-news-title">
      <div class="about-news-thumbs" aria-hidden="true">
        <img src="${NEWS_ITEMS[0].src}" alt="" width="${NEWS_ITEMS[0].width}" height="${NEWS_ITEMS[0].height}" loading="lazy">
        <img src="${NEWS_ITEMS[1].src}" alt="" width="${NEWS_ITEMS[1].width}" height="${NEWS_ITEMS[1].height}" loading="lazy">
      </div>
      <div class="about-news-copy"><span class="section-label">游戏资讯</span><h2 id="about-news-title">版本活动日历</h2><p>《白银之城》活动排期与版本资讯，点击即可查看。</p></div>
      <button type="button" class="btn btn-outline about-news-button" data-view="news"><span>查看游戏资讯</span>${icon("arrowRight")}</button>
    </section>
  </div>`;
}

function fiveStarView() {
  const categories = [
    { key: "characters", label: "角色", kind: "角色", iconName: "role", names: FIVE_STAR_COLLECTION.characters },
    { key: "weapons", label: "动机", kind: "动机", iconName: "star", names: FIVE_STAR_COLLECTION.weapons },
  ];
  const catalog = categories.some((category) => category.key === state.catalogTab) ? state.catalogTab : "characters";
  const activeCategory = categories.find((category) => category.key === catalog) || categories[0];
  const tabs = categories.map((category) => {
    const selected = category.key === catalog;
    return `<button type="button" role="tab" id="catalog-tab-${category.key}" class="catalog-tab${selected ? " active" : ""}" aria-selected="${selected}" aria-controls="catalog-panel-${category.key}" data-action="catalog-tab" data-catalog-tab="${category.key}">${icon(category.iconName)}<span>${category.label}</span><span class="catalog-tab-count">${category.names.length}</span></button>`;
  }).join("");
  const cards = activeCategory.names.map((name, index) => {
    const art = artUrl(name);
    const media = art
      ? `<img src="${esc(art)}" alt="${esc(name)} · 五星${activeCategory.kind}" loading="lazy" decoding="async">`
      : `<span class="catalog-fallback" aria-hidden="true">${esc(Array.from(String(name || "").trim())[0] || "星")}</span>`;
    const detail = catalog === "weapons" && FIVE_STAR_MOTIVE_DETAILS[name];
    return `<figure class="catalog-card catalog-card--${catalog}">
      <div class="catalog-art">${media}${detail ? `<span class="catalog-card-hint" aria-hidden="true">${icon("expand")}<span>查看简介</span></span>` : ""}</div>
      <figcaption class="catalog-caption"><span class="catalog-index" aria-hidden="true">${String(index + 1).padStart(2, "0")}</span><h2 class="catalog-name">${esc(name)}</h2></figcaption>
      ${detail ? `<button type="button" class="catalog-card-hit" data-action="open-motive" data-motive="${esc(name)}" aria-label="查看${esc(name)}的图片和简介" aria-haspopup="dialog"></button>` : ""}
    </figure>`;
  }).join("");
  return `<div class="catalog-view">
    <div class="page-head catalog-page-head">
      <div><span class="section-label">白银之城 · 五星档案</span><h1>五星图鉴</h1></div>
    </div>
    <div class="catalog-tabs" role="tablist" aria-label="五星分类">${tabs}</div>
    <section class="catalog-panel" id="catalog-panel-${catalog}" role="tabpanel" aria-labelledby="catalog-tab-${catalog}" tabindex="0">
      <div class="catalog-grid">${cards}</div>
    </section>
  </div>`;
}

function motiveStoryHtml(description) {
  return String(description || "").split("\n\n").map((block) => {
    const lines = block.split("\n");
    let heading = "";
    if (lines[0] === "升格后") {
      heading = '<h4 class="motive-detail-awakened">升格后</h4>';
      lines.shift();
    }
    return `${heading}<p class="motive-detail-text">${lines.map(esc).join("<br>")}</p>`;
  }).join("");
}

function openMotiveDetail(name) {
  const detail = FIVE_STAR_MOTIVE_DETAILS[name];
  const root = document.getElementById("overlay-root");
  if (!detail || !root || state.busy || state.newsPreview !== null || state.analysisOpen) return;
  const art = artUrl(name);
  const media = art
    ? `<img src="${esc(art)}" alt="${esc(name)} · 五星动机大图" loading="eager" decoding="async">`
    : `<span class="motive-detail-fallback" aria-hidden="true">${esc(Array.from(String(name || "").trim())[0] || "星")}</span>`;
  motiveLightboxReturnFocus = document.activeElement instanceof HTMLElement ? document.activeElement : null;
  state.motivePreview = name;
  root.innerHTML = `<div class="motive-lightbox">
    <div class="motive-lightbox-backdrop" data-action="close-motive-detail" aria-hidden="true"></div>
    <section class="motive-detail" role="dialog" aria-modal="true" aria-labelledby="motive-detail-title">
      <header class="motive-detail-bar">
        <div class="motive-detail-heading">
          <span class="motive-detail-kicker">${icon("star")}<span>五星动机</span></span>
          <h2 id="motive-detail-title">${esc(name)}</h2>
          <div class="motive-detail-meta">
            <span class="motive-detail-chip"><b>身份</b>${esc(detail.identity)}</span>
            <span class="motive-detail-chip"><b>主属性</b>${esc(detail.mainStat)}</span>
          </div>
        </div>
        <button type="button" class="motive-detail-close" data-action="close-motive-detail" aria-label="关闭动机简介" title="关闭（Esc）">${icon("close")}</button>
      </header>
      <div class="motive-detail-scroll">
        <figure class="motive-detail-art">${media}</figure>
        <div class="motive-detail-story">
          <h3 class="motive-detail-story-title">动机简介</h3>
          ${motiveStoryHtml(detail.description)}
          <p class="motive-detail-source">简介来源：<a href="https://www.graynote.cn/motives/" target="_blank" rel="noopener noreferrer">graynote.cn</a></p>
        </div>
      </div>
    </section>
  </div>`;
  document.body.classList.add("motive-lightbox-open");
  const app = document.getElementById("app");
  if (app) app.inert = true;
  const closeButton = root.querySelector(".motive-detail-close");
  if (closeButton) closeButton.focus({ preventScroll: true });
}

function closeMotiveDetail(restoreFocus = true) {
  if (state.motivePreview === null) return;
  state.motivePreview = null;
  const root = document.getElementById("overlay-root");
  if (root) root.innerHTML = "";
  document.body.classList.remove("motive-lightbox-open");
  const app = document.getElementById("app");
  if (app) app.inert = false;
  const previous = motiveLightboxReturnFocus;
  motiveLightboxReturnFocus = null;
  if (restoreFocus && previous && document.contains(previous)) previous.focus({ preventScroll: true });
}

function openNewsImage(index) {
  const item = NEWS_ITEMS[index];
  const root = document.getElementById("overlay-root");
  if (!item || !root || state.busy) return;
  newsLightboxReturnFocus = document.activeElement instanceof HTMLElement ? document.activeElement : null;
  state.newsPreview = index;
  root.innerHTML = `<div class="news-lightbox" role="dialog" aria-modal="true" aria-labelledby="news-lightbox-title" aria-describedby="news-lightbox-summary">
    <div class="news-lightbox-bar">
      <div class="news-lightbox-heading"><h2 id="news-lightbox-title">${esc(item.title)}</h2><p id="news-lightbox-summary">${esc(item.summary)}</p></div>
      <div class="news-lightbox-tools">
        <a class="btn btn-outline btn-sm" href="${item.src}" target="_blank" rel="noopener">${icon("external")}<span>查看原图</span></a>
        <button type="button" class="news-lightbox-close" data-action="close-news-image" aria-label="关闭大图" title="关闭（Esc）">${icon("close")}</button>
      </div>
    </div>
    <div class="news-lightbox-stage" data-action="close-news-image" title="点击图片或空白处关闭">
      <img class="news-lightbox-image" src="${item.src}" width="${item.width}" height="${item.height}" alt="${esc(item.alt)}">
    </div>
  </div>`;
  document.body.classList.add("news-lightbox-open");
  const app = document.getElementById("app");
  if (app) app.inert = true;
  const closeButton = root.querySelector(".news-lightbox-close");
  if (closeButton) closeButton.focus({ preventScroll: true });
}

function closeNewsLightbox(restoreFocus = true) {
  if (state.newsPreview === null) return;
  state.newsPreview = null;
  const root = document.getElementById("overlay-root");
  if (root) root.innerHTML = "";
  document.body.classList.remove("news-lightbox-open");
  const app = document.getElementById("app");
  if (app) app.inert = false;
  const previous = newsLightboxReturnFocus;
  newsLightboxReturnFocus = null;
  if (restoreFocus && previous && document.contains(previous)) previous.focus({ preventScroll: true });
}

/* ---------- 首次使用 ---------- */
function onboardingView() {
  if (state.mobile) return mobileOnboardingView();
  return `<section class="onboarding">
    <div class="onboarding-main">
      <span class="section-label">开始使用</span>
      <h1>还没有抽卡记录</h1>
      <p>在「导入数据」一键读取本机游戏最近六个月的破幕记录；一键读取不可用时，也可以用剪贴板或官方链接 / 备份文件导入。</p>
      <div class="onboarding-steps">
        <div><b>1</b><span>启动游戏并登录，打开一次「破幕记录」，让本机登录缓存就绪。</span></div>
        <div><b>2</b><span>打开「导入数据」，点击「一键读取全部卡池」。</span></div>
        <div><b>3</b><span>五个官方卡池合并后自动生成统计；失败时可改用备用通道。</span></div>
      </div>
      <div class="onboarding-actions"><button type="button" class="btn btn-gold" data-view="import">${icon("import")}前往导入数据</button></div>
      <p class="onboarding-note">记录只保存在本机，不需要注册或登录破幕观测站；一键读取会使用游戏在本机的登录缓存，过程只读，不会修改游戏。</p>
    </div>
  </section>`;
}

function mobileOnboardingView() {
  const standalone = state.standalone;
  return `<section class="onboarding mobile-onboarding">
    <div class="onboarding-main">
      <span class="section-label">${standalone ? "手机独立版 · 本机账簿" : "手机端 · 局域网导入"}</span>
      <h1>还没有抽卡记录</h1>
      <p>${standalone ? "破幕观测站已在这台手机上离线运行。打开「导入数据」，粘贴游戏官方破幕记录链接，或选择 CSV / JSON 备份。" : "手机也可以导入《白银之城》的破幕抽卡记录。打开「导入数据」，粘贴游戏官方破幕记录链接，或选择电脑导出的 CSV / JSON 备份。"}</p>
      <div class="onboarding-steps">
        <div><b>1</b><span>在手机浏览器打开游戏「破幕记录」，复制官方页面的完整链接。</span></div>
        <div><b>2</b><span>打开「导入数据」，粘贴链接，或选择 CSV / JSON 备份文件。</span></div>
        <div><b>3</b><span>导入完成后，这里会显示抽卡统计。</span></div>
      </div>
      <p class="onboarding-note">${standalone ? "账簿只保存在这台手机上，分析、历史和导出都可以离线完成，不需要电脑。卸载应用或清除应用数据会移除账簿，请及时导出备份。" : "这是电脑上的破幕观测站通过同一局域网提供的页面，记录保存在电脑上。"}</p>
    </div>
  </section>`;
}

/* ---------- 数据总览 ---------- */
function heat(n) {
  const v = Number(n);
  if (!Number.isFinite(v)) return "low";
  return v >= 70 ? "high" : v >= 31 ? "mid" : "low";
}

function tileTone(name) {
  let hash = 0;
  for (const ch of String(name || "")) hash = ((hash * 31) + ch.codePointAt(0)) >>> 0;
  return hash % 8;
}

function artUrl(name) {
  const value = state.boot?.art?.[name];
  return typeof value === "string" && value.startsWith("/assets/art/") ? value : "";
}

function itemTile(name, extra = "") {
  const initial = Array.from(String(name || "").trim())[0] || "星";
  const art = artUrl(name);
  if (art) {
    return `<span class="item-tile has-art tile-p${tileTone(name)}${extra ? ` ${extra}` : ""}" aria-hidden="true"><img src="${esc(art)}" alt="" loading="lazy" decoding="async"></span>`;
  }
  return `<span class="item-tile tile-p${tileTone(name)}${extra ? ` ${extra}` : ""}" aria-hidden="true">${esc(initial)}</span>`;
}

function overviewView() {
  const boot = state.boot;
  const a = boot.analytics;
  const s = a.summary;
  const account = boot.selected_account;
  const topStats = [
    ["总抽卡数", int(s.total_pulls), "抽"],
    ["五星总出率", rate(s.gold_rate), ""],
    ["每限定角色需", fixed(s.limited_character?.avg_pulls), "抽"],
    ["每限定动机需", fixed(s.limited_weapon?.avg_pulls), "抽"],
  ].map(([label, value, unit]) => {
    const measured = value !== "—";
    return `<div class="stat"><dt>${label}</dt><dd${measured ? "" : ' class="is-empty"'}>${value}${measured && unit ? `<span class="stat-unit">${unit}</span>` : ""}</dd></div>`;
  }).join("");
  const luckLabel = s.luck?.label || "—";

  return `
  <section class="summary-card" aria-label="抽卡总结">
    <div class="summary-head">
      <div class="summary-title"><span class="section-label">抽卡总结</span></div>
      <button type="button" class="btn btn-gold btn-sm summary-analysis-btn" data-action="generate-analysis">${icon("download")}<span>一键生成分析表</span></button>
    </div>
    <p class="luck-intro">按全部五星的平均出金间隔，你的抽卡评价为：</p>
    <h1 class="summary-headline${s.luck ? "" : " is-muted"}">${esc(luckLabel)}</h1>
    <dl class="top-stats luck-stats" aria-label="抽卡数据">${topStats}</dl>
  </section>
  ${poolPanel(a)}`;
}

function poolPanel(a) {
  const rules = (a.rules && a.rules.length ? a.rules : state.boot?.rules) || [];
  const labels = rules.map((rule) => String(rule.pool_type || "")).filter(Boolean);
  for (const banner of a.banners) if (!labels.includes(banner.pool_type)) labels.push(banner.pool_type);
  if (!state.poolTab || !labels.includes(state.poolTab)) {
    state.poolTab = labels.find((label) => a.banners.some((b) => b.pool_type === label)) || labels[0] || "";
  }
  const active = state.poolTab;
  const tabs = labels.map((label) => {
    const b = a.banners.find((item) => item.pool_type === label);
    return `<button type="button" role="tab" class="pool-tab${label === active ? " active" : ""}" aria-selected="${label === active}" data-action="pool-tab" data-pool="${esc(label)}">${esc(label)}<span class="tab-count">${int(b?.pulls || 0)}</span></button>`;
  }).join("");
  const shownGold = a.gold_items.slice(0, 14);
  const tiles = shownGold.map((item) => `<div class="gold-tile" title="${esc(item.item_name)} · ${esc(item.level_label)} · ${int(item.count)} 条"><span class="gold-art">${itemTile(item.item_name)}<span class="tile-count">×${int(item.count)}</span></span><span class="tile-name">${esc(item.item_name)}</span></div>`).join("");
  const more = a.gold_items.length > shownGold.length ? `<span class="tile-more">+${int(a.gold_items.length - shownGold.length)} 种</span>` : "";
  const goldSummary = a.gold_items.length
    ? `<div class="gold-strip">${tiles}${more}</div>`
    : '<p class="card-note">还没有五星记录。</p>';
  const activeBanner = a.banners.find((b) => b.pool_type === active);
  const activeRule = rules.find((r) => r.pool_type === active);
  const hard = Math.max(1, Number(activeBanner?.hard_pity ?? activeRule?.hard_pity ?? 80));
  let detail = "";
  if (!activeBanner || !activeBanner.pulls) {
    detail = `<div class="pool-empty"><strong>暂无${esc(active)}记录</strong></div>`;
  } else {
    const b = activeBanner;
    const limitedPity = Boolean(b.limited_up_pity);
    const width = (n) => Math.min(100, Math.max(14, (Number(n) / hard) * 100)).toFixed(1);
    // 五星记录按出金时间从早到晚自下而上排列：最新一条紧接在当前进度下方，最早一条在最底部。
    const goldRows = a.gold_history.filter((g) => g.pool_type === active).slice().reverse().map((g) => {
      const n = Number(g.pity_used ?? g.pulls_used) || 0;
      return `<div class="pull-row">
        ${itemTile(g.item_name)}
        <div class="pull-main">
          <div class="pull-head"><span class="pull-name">${esc(g.item_name)}</span><span class="pull-quality">${esc(g.level_label)}</span><time class="pull-time">${esc(timeShort(g.occurred_at))}</time></div>
          <div class="pull-bar heat-${heat(n)}" style="width:${width(n)}%"><span>${int(n)} 抽</span></div>
        </div>
      </div>`;
    }).join("");
    const poolLuck = b.luck?.label || "暂无评级";
    const poolSummary = limitedPity
      ? ""
      : b.luck
        ? `<div class="pool-summary"><span>本池总结</span><strong>${esc(poolLuck)}</strong><small>平均 ${fixed(b.avg_gold_pulls)} 抽出一金</small></div>`
        : `<div class="pool-summary is-muted"><span>本池总结</span><strong>${esc(poolLuck)}</strong><small>尚无五星记录</small></div>`;
    const poolFacts = limitedPity
      ? `<span>抽卡 <b>${int(b.pulls)}</b> 抽</span><span>限定 <b>${int(b.limited_count)}</b> 条 · 出率 <b>${rate(b.limited_rate)}</b></span><span>常驻 <b>${int(b.standard_five_star_count)}</b> 条 · 出率 <b>${rate(b.standard_five_star_rate)}</b></span><span>五星 <b>${int(b.gold_count)}</b> 条 · 总出率 <b>${rate(b.gold_rate)}</b></span><span>平均出金 <b>${fixed(b.avg_gold_pulls)}</b>${b.avg_gold_pulls === null ? "" : " 抽"}</span>`
      : `<span>抽卡 <b>${int(b.pulls)}</b> 抽</span><span>五星 <b>${int(b.gold_count)}</b> 条</span><span>出金率 <b>${rate(b.gold_rate)}</b></span><span>平均出金 <b>${fixed(b.avg_gold_pulls)}</b>${b.avg_gold_pulls === null ? "" : " 抽"}</span>`;
    const currentName = "当前进度";
    const currentSub = `保底上限 ${int(hard)} 抽 · 还差 ${int(b.remaining)} 抽`;
    const currentText = `已垫 ${int(b.current_pity)} 抽`;
    detail = `<div class="pool-facts">${poolFacts}</div>
      ${poolSummary}
      <div class="pull-list">
        <div class="pull-row current-row">
          <span class="item-tile current-tile" aria-hidden="true">?</span>
          <div class="pull-main">
            <div class="pull-head"><span class="pull-name">${currentName}</span><span class="pull-sub">${currentSub}</span></div>
            <div class="pull-bar heat-${heat(b.current_pity)} current-bar" style="width:${width(b.current_pity)}%"><span>${currentText}</span></div>
          </div>
        </div>
        ${goldRows}
      </div>
      <div class="bar-legend"><span><i class="legend-dot heat-low"></i>≤30 抽</span><span><i class="legend-dot heat-mid"></i>31–69 抽</span><span><i class="legend-dot heat-high"></i>≥70 抽</span></div>`;
  }
  return `<section class="card pool-card" aria-label="分卡池记录">
    <div class="pool-intro"><h2>五星记录</h2><p>共 ${int(a.summary.gold_count)} 条，其中常驻五星 ${int(a.qualities.find((q) => q.key === "standard_five_star")?.count)} 条、限定五星 ${int(a.qualities.find((q) => q.key === "limited_five_star")?.count)} 条，共 ${int(a.gold_items.length)} 种。</p></div>
    ${goldSummary}
    <div class="pool-tabs" role="tablist" aria-label="破幕类型">${tabs}</div>
    <div class="pool-body" role="tabpanel">${detail}</div>
  </section>`;
}

/* ---------- 抽卡分析表 ---------- */
const ANALYSIS_FONT = '"Microsoft YaHei UI", "Microsoft YaHei", "PingFang SC", "Noto Sans SC", sans-serif';
let analysisReturnFocus = null;

function analysisModel(a) {
  const rows = [];
  for (const rule of a.rules || []) {
    const banner = a.banners.find((item) => item.pool_type === rule.pool_type);
    rows.push({ pool: rule.pool_type, banner: banner || null, hard: Number(banner?.hard_pity ?? rule.hard_pity ?? 80) });
  }
  for (const banner of a.banners) {
    if (!rows.some((row) => row.pool === banner.pool_type)) {
      rows.push({ pool: banner.pool_type, banner, hard: Number(banner.hard_pity ?? 80) });
    }
  }
  const golds = (a.gold_history || []).slice()
    .sort((x, y) => (Number(x.seq) || 0) - (Number(y.seq) || 0))
    .reverse();
  return { rows, golds };
}

function traceAnalysisRoundRect(ctx, x, y, width, height, radius) {
  const r = Math.max(1, Math.min(radius, width / 2, height / 2));
  ctx.beginPath();
  ctx.moveTo(x + r, y);
  ctx.arcTo(x + width, y, x + width, y + height, r);
  ctx.arcTo(x + width, y + height, x, y + height, r);
  ctx.arcTo(x, y + height, x, y, r);
  ctx.arcTo(x, y, x + width, y, r);
  ctx.closePath();
}

function paintAnalysisPanel(ctx, x, y, width, height, radius, start, end, stroke) {
  traceAnalysisRoundRect(ctx, x, y, width, height, radius);
  ctx.fillStyle = start;
  ctx.fill();
  const gradient = ctx.createLinearGradient(x, y, x + width, y + height);
  gradient.addColorStop(0, start);
  gradient.addColorStop(1, end);
  ctx.fillStyle = gradient;
  ctx.fill();
  traceAnalysisRoundRect(ctx, x, y, width, height, radius);
  ctx.strokeStyle = stroke;
  ctx.lineWidth = 1.5;
  ctx.stroke();
}

function fitAnalysisText(ctx, value, maxWidth) {
  let text = String(value ?? "");
  if (ctx.measureText(text).width <= maxWidth) return text;
  while (text.length && ctx.measureText(`${text}…`).width > maxWidth) text = text.slice(0, -1);
  return text ? `${text}…` : "…";
}

function paintAnalysisSheet() {
  const canvas = document.getElementById("analysis-sheet-canvas");
  const a = state.boot?.analytics;
  const account = state.boot?.selected_account;
  if (!canvas || !a) return null;
  const model = analysisModel(a);
  const s = a.summary;
  const shownGolds = model.golds.slice(0, 12);
  const W = 1200;
  const M = 56;
  const innerW = W - M * 2;
  const heroTop = 166;
  const heroH = 368;
  const tableTitleY = 604;
  const tableTop = 624;
  const tableHead = 54;
  const tableRow = 58;
  const tableHeight = tableHead + model.rows.length * tableRow;
  const tableBottom = tableTop + tableHeight;
  const goldTitleY = tableBottom + 64;
  const goldTop = tableBottom + 86;
  const goldHead = 38;
  const goldRow = 54;
  const goldBottom = goldTop + (shownGolds.length ? goldHead + shownGolds.length * goldRow : 78);
  const footerLineY = goldBottom + 48;
  const footerY = footerLineY + 36;
  const H = footerY + 42;
  const scale = 2;
  canvas.width = W * scale;
  canvas.height = H * scale;
  canvas.style.aspectRatio = `${W} / ${H}`;
  canvas.setAttribute("aria-label", `当前账簿抽卡分析表：${s.luck?.label || "暂无评级"}，共 ${int(s.total_pulls)} 抽、${int(s.gold_count)} 条五星。`);
  const ctx = canvas.getContext("2d");
  ctx.scale(scale, scale);
  ctx.textBaseline = "alphabetic";
  ctx.textAlign = "left";

  const background = ctx.createLinearGradient(0, 0, W, H);
  background.addColorStop(0, "#2a2018");
  background.addColorStop(0.48, "#19130f");
  background.addColorStop(1, "#20170f");
  ctx.fillStyle = background;
  ctx.fillRect(0, 0, W, H);
  const glow = ctx.createRadialGradient(W - 100, 70, 10, W - 100, 70, 560);
  glow.addColorStop(0, "rgba(236, 187, 80, 0.18)");
  glow.addColorStop(1, "rgba(236, 187, 80, 0)");
  ctx.fillStyle = glow;
  ctx.fillRect(0, 0, W, 650);

  const logo = ctx.createLinearGradient(M, 44, M + 62, 106);
  logo.addColorStop(0, "#f4d181");
  logo.addColorStop(1, "#d39936");
  traceAnalysisRoundRect(ctx, M, 44, 62, 62, 17);
  ctx.fillStyle = logo;
  ctx.fill();
  ctx.textAlign = "center";
  ctx.fillStyle = "#21160b";
  ctx.font = `900 35px ${ANALYSIS_FONT}`;
  ctx.fillText("破", M + 31, 88);
  ctx.textAlign = "left";
  ctx.fillStyle = "#f5ead9";
  ctx.font = `800 34px ${ANALYSIS_FONT}`;
  ctx.fillText("破幕观测站", M + 80, 82);
  ctx.fillStyle = "#bca98f";
  ctx.font = `500 20px ${ANALYSIS_FONT}`;
  ctx.fillText("抽卡分析表 · 本地账簿", M + 80, 112);

  ctx.textAlign = "right";
  ctx.fillStyle = "#9b8874";
  ctx.font = `500 18px ${ANALYSIS_FONT}`;
  ctx.fillText("当前账簿", W - M, 62);
  ctx.fillStyle = "#eadac3";
  ctx.font = `700 24px ${ANALYSIS_FONT}`;
  ctx.fillText(fitAnalysisText(ctx, account?.label || "本地账簿", 440), W - M, 92);
  ctx.fillStyle = "#9b8874";
  ctx.font = `500 18px ${ANALYSIS_FONT}`;
  ctx.fillText(`生成时间  ${localStamp(a.generated_at || new Date().toISOString())}`, W - M, 120);
  ctx.textAlign = "left";
  ctx.strokeStyle = "rgba(236, 187, 80, 0.18)";
  ctx.lineWidth = 1.5;
  ctx.beginPath();
  ctx.moveTo(M, 148);
  ctx.lineTo(W - M, 148);
  ctx.stroke();

  paintAnalysisPanel(ctx, M, heroTop, innerW, heroH, 28, "#30241a", "#231b15", "rgba(236, 187, 80, 0.24)");
  const contentX = M + 44;
  ctx.fillStyle = "#d9b981";
  ctx.font = `700 22px ${ANALYSIS_FONT}`;
  ctx.fillText("抽卡总结", contentX, heroTop + 56);
  ctx.fillStyle = "#cfbca4";
  ctx.font = `500 26px ${ANALYSIS_FONT}`;
  ctx.fillText("按全部五星的平均出金间隔，你的抽卡评价为：", contentX, heroTop + 112);
  ctx.fillStyle = s.luck ? "#ffd36b" : "#bda98e";
  ctx.font = `900 ${s.luck ? 86 : 62}px ${ANALYSIS_FONT}`;
  ctx.shadowColor = s.luck ? "rgba(236, 187, 80, 0.28)" : "transparent";
  ctx.shadowBlur = 24;
  ctx.fillText(s.luck?.label || "暂无评级", contentX - 2, heroTop + 214);
  ctx.shadowBlur = 0;
  ctx.shadowColor = "transparent";

  const metrics = [
    ["总抽卡数", int(s.total_pulls), "抽"],
    ["五星总出率", rate(s.gold_rate), ""],
    ["每限定角色需", fixed(s.limited_character?.avg_pulls), "抽"],
    ["每限定动机需", fixed(s.limited_weapon?.avg_pulls), "抽"],
  ];
  const metricStep = (innerW - 88) / metrics.length;
  metrics.forEach(([label, value, unit], index) => {
    const x = contentX + index * metricStep;
    ctx.fillStyle = "#b39f86";
    ctx.font = `500 22px ${ANALYSIS_FONT}`;
    ctx.fillText(label, x, heroTop + 292);
    ctx.fillStyle = "#ffd36b";
    ctx.font = `800 50px ${ANALYSIS_FONT}`;
    ctx.fillText(value, x, heroTop + 351);
    if (value !== "—" && unit) {
      const valueWidth = ctx.measureText(value).width;
      ctx.fillStyle = "#b39f86";
      ctx.font = `600 22px ${ANALYSIS_FONT}`;
      ctx.fillText(unit, x + valueWidth + 8, heroTop + 350);
    }
  });

  ctx.fillStyle = "#f4ede3";
  ctx.font = `800 34px ${ANALYSIS_FONT}`;
  ctx.fillText("卡池分析表", M, tableTitleY);
  ctx.textAlign = "right";
  ctx.fillStyle = "#b8a68f";
  ctx.font = `500 22px ${ANALYSIS_FONT}`;
  ctx.fillText(`共 ${int(s.total_pulls)} 抽 · 五星 ${int(s.gold_count)} 条（限定 ${int(s.limited_count)} · 常驻 ${int(s.standard_five_star_count)}）`, W - M, tableTitleY - 1);
  ctx.textAlign = "left";

  paintAnalysisPanel(ctx, M, tableTop, innerW, tableHeight, 20, "#261e17", "#1e1813", "rgba(236, 187, 80, 0.16)");
  ctx.save();
  traceAnalysisRoundRect(ctx, M, tableTop, innerW, tableHeight, 20);
  ctx.clip();
  ctx.fillStyle = "#2d231a";
  ctx.fillRect(M, tableTop, innerW, tableHead);
  const columns = {
    pool: M + 34, pulls: M + 225, gold: M + 298, rate: M + 396, limitedRate: M + 525,
    avgLimited: M + 658, pity: M + 780, remain: M + 860, note: M + 878,
  };
  const headers = [
    ["卡池", columns.pool, "left"], ["抽数", columns.pulls, "right"], ["五星", columns.gold, "right"],
    ["五星出率", columns.rate, "right"], ["限定出率", columns.limitedRate, "right"], ["每限定需", columns.avgLimited, "right"],
    ["保底进度", columns.pity, "right"], ["距保底", columns.remain, "right"], ["构成 / 评级", columns.note, "left"],
  ];
  ctx.font = `600 21px ${ANALYSIS_FONT}`;
  ctx.fillStyle = "#a8957f";
  for (const [label, x, align] of headers) {
    ctx.textAlign = align;
    ctx.fillText(label, x, tableTop + 34);
  }
  ctx.textAlign = "left";
  model.rows.forEach((row, index) => {
    const top = tableTop + tableHead + index * tableRow;
    const baseline = top + tableRow / 2 + 9;
    if (index > 0) {
      ctx.strokeStyle = "#352a20";
      ctx.lineWidth = 1;
      ctx.beginPath();
      ctx.moveTo(M + 20, top);
      ctx.lineTo(W - M - 20, top);
      ctx.stroke();
    }
    const b = row.banner;
    const has = Boolean(b && Number(b.pulls) > 0);
    ctx.font = `700 27px ${ANALYSIS_FONT}`;
    ctx.fillStyle = "#f5e9d5";
    ctx.textAlign = "left";
    ctx.fillText(fitAnalysisText(ctx, row.pool, 175), columns.pool, baseline);
    ctx.font = `600 26px ${ANALYSIS_FONT}`;
    ctx.fillStyle = "#d9c7ae";
    const limitedPity = has && Boolean(b.limited_up_pity);
    const values = has
      ? [
          ["pulls", int(b.pulls)],
          ["gold", int(b.gold_count)],
          ["rate", rate(b.gold_rate)],
          ["limitedRate", limitedPity ? rate(b.limited_rate) : "—"],
          ["avgLimited", limitedPity ? fixed(b.avg_limited_pulls) : "—"],
          ["pity", `${int(b.current_pity)} / ${int(row.hard)}`],
          ["remain", int(b.remaining ?? row.hard)],
        ]
      : ["pulls", "gold", "rate", "limitedRate", "avgLimited", "pity", "remain"].map((key) => [key, "—"]);
    for (const [key, value] of values) {
      ctx.textAlign = "right";
      ctx.fillText(value, columns[key], baseline);
    }
    ctx.textAlign = "left";
    ctx.font = `600 21px ${ANALYSIS_FONT}`;
    ctx.fillStyle = !has ? "#9a8873" : limitedPity ? "#d9b981" : b.luck ? "#ffd36b" : "#a38e75";
    const rowNote = !has
      ? "—"
      : limitedPity
        ? `限定${int(b.limited_count)} · 常驻${int(b.standard_five_star_count)}`
        : b.luck?.label || "暂无评级";
    ctx.fillText(fitAnalysisText(ctx, rowNote, 198), columns.note, baseline);
  });
  ctx.restore();

  ctx.fillStyle = "#f4ede3";
  ctx.font = `800 34px ${ANALYSIS_FONT}`;
  ctx.fillText("五星记录", M, goldTitleY);
  ctx.textAlign = "right";
  ctx.fillStyle = "#b8a68f";
  ctx.font = `500 22px ${ANALYSIS_FONT}`;
  const goldCaption = model.golds.length
    ? `共 ${int(model.golds.length)} 条${model.golds.length > shownGolds.length ? ` · 展示最近 ${shownGolds.length} 条` : ""}`
    : "尚无五星记录";
  ctx.fillText(goldCaption, W - M, goldTitleY - 1);
  ctx.textAlign = "left";

  paintAnalysisPanel(ctx, M, goldTop, innerW, goldBottom - goldTop, 20, "#261e17", "#1e1813", "rgba(236, 187, 80, 0.16)");
  if (!shownGolds.length) {
    ctx.fillStyle = "#a99680";
    ctx.font = `500 24px ${ANALYSIS_FONT}`;
    ctx.fillText("还没有五星记录。", M + 34, goldTop + 48);
  } else {
    ctx.save();
    traceAnalysisRoundRect(ctx, M, goldTop, innerW, goldBottom - goldTop, 20);
    ctx.clip();
    ctx.fillStyle = "rgba(236, 187, 80, 0.055)";
    ctx.fillRect(M, goldTop, innerW, goldHead);
    const goldColumns = {
      ordinal: M + 34, name: M + 100, type: M + 374, pool: M + 500,
      quality: M + 650, used: M + 810, time: W - M - 18,
    };
    const goldHeaders = [
      ["序号", goldColumns.ordinal, "left"], ["五星名称", goldColumns.name, "left"],
      ["物品类型", goldColumns.type, "left"], ["破幕类型", goldColumns.pool, "left"],
      ["品质", goldColumns.quality, "left"], ["保底进度", goldColumns.used, "right"], ["破幕时间", goldColumns.time, "right"],
    ];
    ctx.font = `600 20px ${ANALYSIS_FONT}`;
    ctx.fillStyle = "#a8957f";
    for (const [label, x, align] of goldHeaders) {
      ctx.textAlign = align;
      ctx.fillText(label, x, goldTop + 26);
    }
    ctx.textAlign = "left";
    shownGolds.forEach((g, index) => {
      const top = goldTop + goldHead + index * goldRow;
      const baseline = top + goldRow / 2 + 8;
      if (index > 0) {
        ctx.strokeStyle = "#352a20";
        ctx.lineWidth = 1;
        ctx.beginPath();
        ctx.moveTo(M + 20, top);
        ctx.lineTo(W - M - 20, top);
        ctx.stroke();
      }
      ctx.font = `600 21px ${ANALYSIS_FONT}`;
      ctx.fillStyle = "#b29a7d";
      ctx.fillText(String(g.ordinal ?? "").padStart(2, "0"), goldColumns.ordinal, baseline);
      ctx.font = `700 26px ${ANALYSIS_FONT}`;
      ctx.fillStyle = "#ffe1a1";
      ctx.fillText(fitAnalysisText(ctx, g.item_name, 230), goldColumns.name, baseline);
      ctx.font = `500 23px ${ANALYSIS_FONT}`;
      ctx.fillStyle = "#c9b59e";
      ctx.fillText(fitAnalysisText(ctx, g.item_type, 112), goldColumns.type, baseline);
      ctx.fillText(fitAnalysisText(ctx, g.pool_type, 130), goldColumns.pool, baseline);
      ctx.fillStyle = Number(g.level) >= 4 ? "#ffd36b" : "#d4b888";
      ctx.fillText(fitAnalysisText(ctx, g.level_label, 132), goldColumns.quality, baseline);
      ctx.textAlign = "right";
      ctx.font = `600 23px ${ANALYSIS_FONT}`;
      ctx.fillStyle = "#d8c5ad";
      const pityUsed = g.pity_used ?? g.pulls_used;
      ctx.fillText(pityUsed === null || pityUsed === undefined ? "—" : `${int(pityUsed)} 抽`, goldColumns.used, baseline);
      ctx.font = `500 20px ${ANALYSIS_FONT}`;
      ctx.fillStyle = "#b09c85";
      ctx.fillText(timeFull(g.occurred_at), goldColumns.time, baseline);
      ctx.textAlign = "left";
    });
    ctx.restore();
  }

  ctx.strokeStyle = "rgba(236, 187, 80, 0.15)";
  ctx.lineWidth = 1;
  ctx.beginPath();
  ctx.moveTo(M, footerLineY);
  ctx.lineTo(W - M, footerLineY);
  ctx.stroke();
  ctx.fillStyle = "#a9947a";
  ctx.font = `600 20px ${ANALYSIS_FONT}`;
  ctx.fillText(`破幕观测站 ${versionLabel()} · 本机生成，数据未上传`, M, footerY);
  ctx.textAlign = "right";
  ctx.fillStyle = "#8b7864";
  ctx.font = `500 19px ${ANALYSIS_FONT}`;
  ctx.fillText("抽卡评级仅供娱乐参考，不代表官方概率", W - M, footerY);
  ctx.textAlign = "left";
  return canvas;
}

function analysisSheetHtml() {
  return `<div class="analysis-sheet-layer">
    <div class="analysis-sheet-backdrop" data-action="close-analysis-sheet" aria-hidden="true"></div>
    <section class="analysis-sheet-dialog" role="dialog" aria-modal="true" aria-labelledby="analysis-sheet-title">
      <header class="analysis-sheet-bar">
        <div class="analysis-sheet-heading"><span class="section-label">本机生成 · 可保存分享</span><h2 id="analysis-sheet-title">抽卡分析表</h2></div>
        <div class="analysis-sheet-tools">
          <button type="button" class="btn btn-gold btn-sm" data-action="download-analysis-image">${icon("download")}<span>保存分析表图片</span></button>
          <button type="button" class="analysis-sheet-close" data-action="close-analysis-sheet" aria-label="关闭分析表" title="关闭（Esc）">${icon("close")}</button>
        </div>
      </header>
      <div class="analysis-sheet-scroll">
        <div class="analysis-sheet-frame"><canvas id="analysis-sheet-canvas" role="img" aria-label="当前账簿的抽卡分析表"></canvas></div>
        <p class="analysis-sheet-note">${icon("shield")}<span>分析表由本机账簿即时生成，只包含当前账簿的统计与五星记录；不会额外访问网络。保存图片后可分享到社交平台。</span></p>
      </div>
    </section>
  </div>`;
}

function openAnalysisSheet() {
  const root = document.getElementById("overlay-root");
  if (!state.boot?.analytics || !root || state.busy) return;
  if (state.newsPreview !== null) closeNewsLightbox(false);
  analysisReturnFocus = document.activeElement instanceof HTMLElement ? document.activeElement : null;
  state.analysisOpen = true;
  root.innerHTML = analysisSheetHtml();
  document.body.classList.add("analysis-sheet-open");
  const app = document.getElementById("app");
  if (app) app.inert = true;
  paintAnalysisSheet();
  const closeButton = root.querySelector(".analysis-sheet-close");
  if (closeButton) closeButton.focus({ preventScroll: true });
}

function closeAnalysisSheet(restoreFocus = true) {
  if (!state.analysisOpen) return;
  state.analysisOpen = false;
  const root = document.getElementById("overlay-root");
  if (root) root.innerHTML = "";
  document.body.classList.remove("analysis-sheet-open");
  const app = document.getElementById("app");
  if (app) app.inert = false;
  const previous = analysisReturnFocus;
  analysisReturnFocus = null;
  if (restoreFocus && previous && document.contains(previous)) previous.focus({ preventScroll: true });
}

function analysisImageFilename() {
  const now = new Date();
  const pad = (n) => String(n).padStart(2, "0");
  return `破幕观测站-抽卡分析表-${now.getFullYear()}${pad(now.getMonth() + 1)}${pad(now.getDate())}-${pad(now.getHours())}${pad(now.getMinutes())}.png`;
}

function downloadAnalysisImage() {
  const canvas = document.getElementById("analysis-sheet-canvas");
  if (!canvas) return;
  let dataUrl;
  try {
    dataUrl = canvas.toDataURL("image/png");
  } catch (error) {
    toast("分析表图片生成失败", "error", "请关闭弹窗后重试。");
    return;
  }
  const filename = analysisImageFilename();
  if (window.PomuNative && typeof window.PomuNative.saveAnalysisImage === "function") {
    try {
      window.PomuNative.saveAnalysisImage(dataUrl.slice(dataUrl.indexOf(",") + 1), filename);
      toast("正在准备保存分析表图片", "info", "请在系统窗口中选择要保存到的位置。");
    } catch (error) {
      toast("无法保存分析表图片", "error", "请稍后重试。");
    }
    return;
  }
  if (state.standalone) {
    toast("当前手机版本还不能保存分析表图片", "error", "请更新到包含此功能的最新安装包后再试。");
    return;
  }
  const link = document.createElement("a");
  link.href = dataUrl;
  link.download = filename;
  document.body.appendChild(link);
  link.click();
  link.remove();
  toast("分析表图片已生成", "success", "PNG 图片已保存到浏览器的下载位置。");
}

/* ---------- 抽卡记录 ---------- */
function historyView() {
  const h = state.history;
  const options = ['<option value="">全部类型</option>', ...h.banners.map((b) => `<option value="${esc(b)}"${b === h.pool ? " selected" : ""}>${esc(b)}</option>`)].join("");
  const toolbar = `<section class="card toolbar-card">
    <div class="toolbar">
      <div class="segmented" role="group" aria-label="记录范围">
        <button type="button" class="seg-btn active" aria-pressed="true">全部记录</button>
      </div>
      <select id="history-pool" class="control" aria-label="按破幕类型筛选">${options}</select>
    </div>
    <div class="result-meta"><span>当前筛选：<strong>全部记录${h.pool ? ` · ${esc(h.pool)}` : ""}</strong>，共 <strong>${int(h.total)}</strong> 条</span><span>${h.total ? `第 ${int(h.offset + 1)}–${int(Math.min(h.offset + h.items.length, h.total))} 条` : ""}</span></div>
  </section>`;
  let body;
  if (h.loading) {
    body = `<div class="loading-line"><span class="mini-spinner"></span>正在读取记录…</div>`;
  } else if (h.error) {
    body = `<div class="table-empty"><div>${esc(h.error.message || "读取记录时遇到问题。")}</div><button type="button" class="btn btn-outline btn-sm" data-action="history-retry">${icon("refresh")}重试</button></div>`;
  } else if (!h.items.length) {
    body = `<div class="table-empty"><div>${h.total === 0 && !h.pool ? "还没有五星记录。" : "当前筛选下没有匹配的记录。"}</div></div>`;
  } else {
    body = goldTable(h.items);
  }
  return `<div class="page-head"><div><h1>抽卡记录</h1><p>按出金先后查看，序号从早到晚排列。</p></div></div>
    ${toolbar}
    <section class="card table-card">${body}${!h.loading && !h.error ? pagination(h) : ""}</section>`;
}

function qualityPill(level, label) {
  return `<span class="quality-pill level-${Number(level) || 0}">${esc(label)}</span>`;
}
function goldTable(items) {
  const rows = items.map((g) => `<tr>
    <td class="num muted-small">${int(g.ordinal)}</td>
    <td><span class="name-cell">${itemTile(g.item_name, "item-tile--tiny")}<span>${esc(g.item_name)}</span></span></td>
    <td>${esc(g.item_type)}</td><td>${esc(g.pool_type)}</td>
    <td>${qualityPill(g.level, g.level_label)}</td>
    <td class="num">${esc(g.occurred_at)}</td>
  </tr>`).join("");
  return `<div class="table-scroll"><table class="ledger-table"><thead><tr><th>序号</th><th>五星名称</th><th>物品类型</th><th>破幕类型</th><th>品质</th><th>破幕时间</th></tr></thead><tbody>${rows}</tbody></table></div>`;
}
function pageNumbers(current, total) {
  if (total <= 7) return Array.from({ length: total }, (_, i) => i + 1);
  const pages = [1];
  if (current > 4) pages.push("…");
  for (let p = Math.max(2, current - 1); p <= Math.min(total - 1, current + 1); p++) pages.push(p);
  if (current < total - 3) pages.push("…");
  pages.push(total);
  return pages;
}
function pagination(h) {
  if (!h.total) return "";
  const totalPages = Math.max(1, Math.ceil(h.total / h.limit));
  const current = Math.min(totalPages, Math.floor(h.offset / h.limit) + 1);
  const buttons = pageNumbers(current, totalPages).map((p) => p === "…" ? '<span class="muted-small">…</span>' : `<button type="button" class="page-btn${p === current ? " active" : ""}" data-action="history-page" data-page="${p}"${p === current ? ' aria-current="page"' : ""}>${p}</button>`).join("");
  return `<div class="pagination"><span>每页 ${int(h.limit)} 条 · 共 ${int(totalPages)} 页</span><div class="pager-buttons"><button type="button" class="page-btn" data-action="history-page" data-page="${current - 1}"${current <= 1 ? " disabled" : ""}>上一页</button>${buttons}<button type="button" class="page-btn" data-action="history-page" data-page="${current + 1}"${current >= totalPages ? " disabled" : ""}>下一页</button></div></div>`;
}

/* ---------- 导入数据 ---------- */
function clipboardPanel(clip, rules = []) {
  if (!clip) {
    return `<div class="clip-loading"><span class="status-dot off"></span><span>正在读取收集进度…</span></div>`;
  }
  const series = clip.series || [];
  const seriesByLabel = new Map(series.map((item) => [item.label, item]));
  const labels = (rules || []).map((rule) => String(rule?.pool_type || "")).filter(Boolean);
  for (const item of series) if (!labels.includes(item.label)) labels.push(item.label);
  const ready = Boolean(clip.ready);
  const seriesHtml = labels.length
    ? labels.map((label) => {
      const s = seriesByLabel.get(label);
      if (!s) {
        return `<div class="clip-series is-waiting" data-series-state="waiting" data-pool="${esc(label)}">
          <div class="clip-series-head"><span class="clip-series-name">${esc(label)}</span><span class="clip-badge waiting">未开始</span></div>
          <div class="clip-progress is-idle" role="progressbar" aria-label="${esc(label)}收集进度" aria-valuemin="0" aria-valuemax="0" aria-valuenow="0"><i style="width:0%"></i></div>
          <div class="clip-series-meta">在游戏「破幕记录」切换到「${esc(label)}」，从第 1 页开始 Ctrl+A、Ctrl+C。</div>
        </div>`;
      }
      const pct = s.total_pages ? Math.round((s.collected_pages / s.total_pages) * 100) : 0;
      return `<div class="clip-series${s.complete ? " is-complete" : ""}" data-series-state="${s.complete ? "complete" : "collecting"}" data-pool="${esc(s.label)}">
        <div class="clip-series-head"><div><span class="clip-series-name">${esc(s.label)}</span><span class="clip-pages">${int(s.collected_pages)} / ${int(s.total_pages)} 页</span></div><span class="clip-badge${s.complete ? " done" : ""}">${s.complete ? `${icon("check")}已收齐` : "收集中"}</span></div>
        <div class="clip-progress" role="progressbar" aria-label="${esc(s.label)}收集进度" aria-valuemin="0" aria-valuemax="${Number(s.total_pages) || 0}" aria-valuenow="${Number(s.collected_pages) || 0}"><i style="width:${pct}%"></i></div>
        <div class="clip-series-meta">已收录 ${int(s.row_count)} 条${s.gold_count ? ` · 其中五星 ${int(s.gold_count)} 条` : ""}${s.complete ? "" : ` · 还差 ${int(s.missing_count)} 页`}</div>
      </div>`;
    }).join("")
    : `<div class="clip-empty">在游戏里复制任意一页记录后，这里会显示收集进度。</div>`;
  const event = clip.last_event;
  const evTone = event?.kind === "error" ? " is-error" : event?.kind === "complete" ? " is-complete" : event?.kind === "reset" ? " is-reset" : "";
  const eventHtml = event
    ? `<div class="clip-event${evTone}" role="status">${icon(event.kind === "error" || event.kind === "reset" ? "warning" : event.kind === "complete" ? "check" : "info")}<div><span>${esc(event.message)}</span>${event.hint ? `<small>${esc(event.hint)}</small>` : ""}</div><time>${esc(event.at || "")}</time></div>`
    : "";
  const readyHtml = ready
    ? `<div class="clip-ready">${icon("check")}<span>已收齐 ${int(series.filter((item) => item.complete).length)} / ${int(labels.length)} 类 · ${int(clip.complete_pages)} 页 · ${int(clip.row_count)} 条记录 · 五星 ${int(clip.gold_count)} 条</span></div>`
    : "";
  return `<div class="clip-panel">
    <div class="clip-stage-head"><span><span class="status-dot${series.length ? "" : " off"}"></span>本次收集进度</span><small>${ready ? "可导入已收齐的类型" : "每类全部页面收齐后可导入"}</small></div>
    <div class="clip-series-list">${seriesHtml}</div>
    ${eventHtml}${readyHtml}
    <div class="clip-actions">
      <button type="button" class="btn btn-gold btn-wide" data-action="import-clipboard"${ready ? "" : " disabled"}>${icon("import")}导入已收齐的记录</button>
      <div class="clip-secondary-actions">
        <button type="button" class="btn btn-outline btn-sm" data-action="capture-clipboard">${icon("paste")}读取当前剪贴板</button>
        ${series.length ? `<button type="button" class="btn btn-ghost btn-sm" data-action="reset-clipboard">${icon("refresh")}清空收集进度</button>` : ""}
      </div>
    </div>
  </div>`;
}

function importView() {
  const boot = state.boot;
  const account = boot.selected_account;
  const rules = boot.rules || [];
  const direct = boot.direct || { supported: false, ready: false, count: 0, message: "当前版本没有提供一键读取接口，请使用下方备用通道。" };
  const directReady = Boolean(direct.supported && direct.ready);
  const directTone = directReady ? "" : direct.supported ? " warn" : " off";
  const directState = directReady ? "ready" : direct.supported ? "waiting" : "off";
  const directTitle = directReady ? "本机游戏登录已就绪" : direct.supported ? "等待本机游戏登录缓存" : "当前平台不支持一键读取";

  return `
  <div class="page-head"><div><h1>导入数据</h1><p>桌面版可以一键读取最近六个月的五个官方卡池；也可以让手机扫描下方二维码，用官方记录链接或备份文件导入。读取失败时，下方剪贴板和链接 / 备份文件仍可作为备用通道。</p></div></div>

  <section class="card direct-hero" aria-label="一键读取破幕记录">
    <div class="direct-hero-main">
      <div class="direct-kicker"><span class="badge-direct">主入口</span><span class="direct-platform">${icon("shield")}Windows 桌面版 · 本机直读</span></div>
      <h2>一键读取破幕记录</h2>
      <p class="direct-lead">不用扫码，不用逐页复制。读取本机游戏登录缓存后，顺序读取五个官方卡池，再把这一整份记录写入本机账簿。</p>
      <div class="direct-status is-${directState}">
        <span class="status-dot${directTone}"></span>
        <div><strong>${directTitle}</strong><p>${esc(direct.message || "尚未检测本机游戏登录缓存。")}</p></div>
      </div>
      <div class="direct-actions">
        <button type="button" class="btn btn-gold direct-button" data-action="import-direct"${directReady ? "" : " disabled"}>${icon("download")}一键读取全部卡池</button>
        <button type="button" class="btn btn-ghost btn-sm" data-action="refresh-direct">${icon("refresh")}重新检测</button>
      </div>
      <p class="direct-privacy">${icon("shield")}<span>只读取游戏登录缓存与官方记录接口。登录凭证仅在本次请求的内存中使用，不写入账簿、导出文件或日志；不设置代理、不安装证书，也不会修改游戏。首次点击时会说明用途并请你确认。</span></p>
    </div>
    <aside class="direct-how" aria-label="一键读取说明">
      <h3>读取前确认</h3>
      <ol class="guide-steps direct-steps">
        <li><b>1</b><div><strong>启动游戏并登录</strong><p>登录到要导入记录的角色，让游戏在本机保存登录状态。</p></div></li>
        <li><b>2</b><div><strong>打开一次「破幕记录」</strong><p>让游戏生成或刷新本机登录缓存，然后回到这个页面。</p></div></li>
        <li><b>3</b><div><strong>点击一键读取</strong><p>五个卡池顺序读取、合并去重；全部成功后一次性写入。中途失败不会改动现有账簿。</p></div></li>
      </ol>
      <p class="small-note">最近六个月。官方记录可能有约 1 小时延迟；如果提示登录已过期，请重新打开「破幕记录」，或改用下方备用通道。</p>
    </aside>
  </section>

  <section class="card mobile-access" aria-label="手机端导入">
    <div id="mobile-access">${mobileAccessBody()}</div>
  </section>

  <div class="backup-intro">
    <div><span class="section-label">备用通道</span><h2>一键读取不可用时，还有这两种方法</h2></div>
    <p>没有本机登录缓存、登录已过期，或想直接粘贴记录 / 导入备份文件时使用。两种方式都会写入同一本账簿。</p>
  </div>
  <div class="backup-layout">
    <section class="card backup-card backup-clipboard" aria-label="备用一：剪贴板逐页导入">
      <div class="card-head"><h2><span class="backup-index">备用 1</span>剪贴板逐页导入</h2><span class="card-meta">手动 · 逐页</span></div>
      <p class="card-desc">在游戏「破幕记录」里按破幕类型逐页复制：按 Ctrl+A，再按 Ctrl+C，然后翻页继续。限时剧目、限时独白、固定剧目、固定独白各有一个收集槽，每类全部页面收齐后即可导入。</p>
      <section id="clipboard-live" aria-live="polite">${clipboardPanel(state.clipboard, rules)}</section>
      <p class="small-note">只读取记录表格，剪贴板原文不落盘。再次导入同一类型会更新该类型；其他已保存类型保留。</p>
    </section>
    <section class="card backup-card backup-alternatives" aria-label="备用二：官方链接或备份文件">
      <div class="card-head"><h2><span class="backup-index">备用 2</span>官方链接 / 备份文件</h2></div>
      <p class="card-desc">手动取得官方记录页的临时跳转链接，或使用以前导出的 CSV / JSON 备份。两条路都只在本机处理，失败时不会写入数据。</p>
      <div class="backup-block">
        <h3>${icon("link")}官方记录临时链接</h3>
        <p>手机端打开游戏进入破幕记录，断开网络，刷新页面，复制 URL 官方记录链接。</p>
        <textarea id="link-input" class="control paste-area" spellcheck="false" autocomplete="off" autocapitalize="off" placeholder="粘贴官方破幕记录临时链接" aria-label="旧版官方破幕记录临时链接"></textarea>
        <div id="link-error" class="inline-error" role="alert" hidden></div>
        <button type="button" class="btn btn-outline btn-wide" data-action="import-link">${icon("arrowRight")}读取临时链接</button>
      </div>
      <div class="backup-divider"><span>或者</span></div>
      <div class="backup-block">
        <h3>${icon("file")}CSV / JSON 备份文件</h3>
        <p>支持破幕观测站导出的记录文件；会保存为独立的本地账簿，不覆盖已有账簿。</p>
        <button type="button" class="btn btn-outline btn-wide" data-action="choose-import-file">${icon("import")}选择 CSV / JSON 文件</button>
      </div>
    </section>
  </div>

  <div class="settings-grid">
    <section class="card settings-panel">
      <div class="card-head"><h2>数据管理</h2><span class="card-meta">保存在本机</span></div>
      <p class="card-desc">导出只包含抽卡记录和分析摘要，不含链接、票据或令牌。移除账簿后无法恢复，请先导出备份。</p>
      <div class="manage-actions">
        ${account ? `<button type="button" class="btn btn-outline btn-sm" data-action="export-csv">${icon("download")}导出 CSV</button><button type="button" class="btn btn-outline btn-sm" data-action="export-json">${icon("file")}导出 JSON</button>` : ""}
        ${account ? `<button type="button" class="btn btn-danger btn-sm" data-action="delete-current">${icon("trash")}移除当前账簿</button>` : ""}
      </div>
      <p class="small-note">一键读取、剪贴板与 CSV / JSON 导入都只在本机保存账簿。只有读取官方记录（一键读取或导入临时链接）时才会访问官方接口；没有遥测或第三方脚本。</p>
    </section>
  </div>`;
}

/* ---------- 手机端与局域网入口 ---------- */
function mobileQrSvg(url) {
  try {
    if (typeof qrcode !== "function") throw new Error("二维码组件未加载");
    const qr = qrcode(0, "M");
    qr.addData(url);
    qr.make();
    const border = 4;
    const count = qr.getModuleCount();
    const total = count + border * 2;
    const parts = [];
    for (let row = 0; row < count; row += 1) {
      for (let col = 0; col < count; col += 1) {
        if (qr.isDark(row, col)) parts.push(`M${col + border} ${row + border}h1v1h-1z`);
      }
    }
    return `<svg class="mobile-qr" xmlns="http://www.w3.org/2000/svg" viewBox="0 0 ${total} ${total}" role="img" aria-label="手机端导入专属二维码" shape-rendering="crispEdges"><rect width="${total}" height="${total}" fill="#fffaf0"/><path d="${parts.join("")}" fill="#1b140e"/></svg>`;
  } catch (error) {
    return `<div class="qr-fallback">${icon("warning")}<span>二维码暂时无法生成，请复制专属链接。</span></div>`;
  }
}

function mobileAccessBody() {
  if (state.mobileAccessError) {
    const error = state.mobileAccessError;
    return `<div class="mobile-access-notice is-error">${icon("warning")}<div><strong>手机端导入地址暂时不可用</strong><p>${esc(error.message || "没有检测到可用的局域网地址。")}</p>${error.hint ? `<small>${esc(error.hint)}</small>` : ""}</div></div>
      <div class="mobile-access-actions"><button type="button" class="btn btn-outline btn-sm" data-action="refresh-mobile-access">${icon("refresh")}重新检测地址</button></div>`;
  }
  if (!state.mobileAccess) {
    return `<div class="mobile-access-loading"><span class="mini-spinner"></span><span>正在检测手机端导入地址…</span></div>`;
  }
  const access = state.mobileAccess;
  if (!access.enabled) {
    return `<div class="mobile-access-head"><h2>手机端导入</h2><span class="card-meta">未开启</span></div>
      <div class="mobile-access-notice">${icon("info")}<div><strong>当前以「仅本机」模式启动</strong><p>本次没有监听局域网，手机无法通过链接或二维码访问。关闭破幕观测站，去掉启动参数 <code>--local-only</code> 后重新打开，即可在「导入数据」页看到手机二维码和专属链接。</p></div></div>`;
  }
  const urls = access.urls || [];
  if (!urls.length) {
    return `<div class="mobile-access-head"><h2>手机端导入</h2><span class="badge-gold">未检测到地址</span></div>
      <div class="mobile-access-notice">${icon("warning")}<div><strong>没有检测到可用的局域网地址</strong><p>请让电脑连接 Wi-Fi 或以太网，稍等片刻后点击「重新检测地址」。手机和电脑需要连接同一个局域网。</p></div></div>
      <div class="mobile-access-actions"><button type="button" class="btn btn-outline btn-sm" data-action="refresh-mobile-access">${icon("refresh")}重新检测地址</button></div>`;
  }
  const main = urls[0];
  const otherUrls = urls.slice(1)
    .map((url, index) => ({ url, name: access.addresses?.[index + 1]?.name || "" }))
    .filter((item) => !/(vmware|vmnet|virtualbox|hyper-?v|vethernet|wsl|docker|loopback|vpn|tap-windows|tailscale|zerotier)/i.test(item.name));
  const otherHtml = otherUrls.length ? `<details class="mobile-alt">
      <summary>其他可用网卡地址（${otherUrls.length}）</summary>
      <p class="small-note">当前主地址打不开时，可让手机连接同一网络后尝试下面的地址。</p>
      ${otherUrls.map((item) => `<div class="mobile-alt-row">
        <span class="mobile-alt-name">${esc(item.name || "其他地址")}</span>
        <div class="mobile-link-row is-compact"><input class="control mobile-link-output" type="text" readonly value="${esc(item.url)}" aria-label="${esc(item.name || "其他网卡")}的手机导入链接"><button type="button" class="btn btn-outline btn-sm" data-action="copy-mobile-link" data-url="${esc(item.url)}">${icon("link")}复制</button></div>
      </div>`).join("")}
    </details>` : "";
  return `<div class="mobile-access-layout">
    <div class="mobile-access-copy">
      <div class="mobile-access-head"><h2>手机端导入</h2><span class="badge-gold">同一局域网</span></div>
      <p class="card-desc">用手机扫描二维码，或复制专属链接在手机浏览器打开。手机端可导入官方记录链接，也可以上传 CSV / JSON 备份。</p>
      <ol class="mobile-access-steps">
        <li><b>1</b><span>让手机和电脑连接同一个 Wi-Fi / 局域网</span></li>
        <li><b>2</b><span>用相机扫码，或在手机浏览器打开专属链接</span></li>
        <li><b>3</b><span>在手机「导入数据」页粘贴官方记录链接，或上传备份文件</span></li>
      </ol>
      <div class="mobile-link-row">
        <input id="mobile-link-output" class="control mobile-link-output" type="text" readonly value="${esc(main)}" aria-label="手机端导入专属链接">
        <button type="button" class="btn btn-outline" data-action="copy-mobile-link" data-url="${esc(main)}">${icon("link")}复制链接</button>
      </div>
      <div class="mobile-access-actions">
        <button type="button" class="btn btn-ghost btn-sm" data-action="refresh-mobile-access">${icon("refresh")}重新检测地址</button>
        <button type="button" class="btn btn-outline btn-sm" data-action="rotate-mobile-link">${icon("refresh")}刷新手机链接</button>
      </div>
      ${otherHtml}
      <p class="small-note">专属链接包含本次启动的随机访问凭证，请勿转发。刷新手机链接后，已打开的手机页面和旧二维码会立即失效。</p>
    </div>
    <div class="mobile-access-qr">
      <div class="qr-frame">${mobileQrSvg(main)}</div>
      <span>手机扫码打开</span>
    </div>
  </div>`;
}

function updateMobileAccessBox() {
  const box = document.getElementById("mobile-access");
  if (box) box.innerHTML = mobileAccessBody();
}

async function loadMobileAccess() {
  if (state.mobile) return;
  try {
    state.mobileAccess = await api("/api/mobile/access");
    state.mobileAccessError = null;
  } catch (error) {
    state.mobileAccessError = error;
  }
  updateMobileAccessBox();
}

async function refreshMobileAccess() {
  if (state.busy) return;
  state.busy = true;
  try {
    state.mobileAccess = await api("/api/mobile/access");
    state.mobileAccessError = null;
    toast("已重新检测手机端导入地址", "success");
  } catch (error) {
    state.mobileAccessError = error;
    toast(error.message || "没有检测到可用的手机端地址。", "error", error.hint || "");
  } finally {
    state.busy = false;
    updateMobileAccessBox();
  }
}

async function rotateMobileLink() {
  if (state.busy) return;
  if (!window.confirm("刷新手机链接会立即使旧链接、旧二维码和已打开的手机页面失效，需要重新扫码。\n\n确定刷新吗？")) return;
  state.busy = true;
  try {
    const data = await api("/api/mobile/rotate", { method: "POST", body: "{}" });
    state.mobileAccess = data;
    state.mobileAccessError = null;
    toast("手机访问链接已刷新", "success", "旧链接已失效，请用手机重新扫描上方的新二维码。");
  } catch (error) {
    toast(error.message || "手机访问链接没有刷新成功。", "error", error.hint || "");
  } finally {
    state.busy = false;
    updateMobileAccessBox();
  }
}

async function copyMobileLink(value) {
  const text = value || state.mobileAccess?.urls?.[0] || "";
  if (!text) return;
  let copied = false;
  try {
    if (navigator.clipboard?.writeText) {
      await navigator.clipboard.writeText(text);
      copied = true;
    }
  } catch (error) { copied = false; }
  if (!copied) {
    const area = document.createElement("textarea");
    area.value = text;
    area.setAttribute("readonly", "");
    area.style.position = "fixed";
    area.style.opacity = "0";
    document.body.appendChild(area);
    area.select();
    try { copied = document.execCommand("copy"); } catch (error) { copied = false; }
    area.remove();
  }
  if (copied) toast("手机端链接已复制", "success", "请发送到手机浏览器打开；也可以直接用手机扫描二维码。");
  else toast("没有复制成功", "error", "请选中链接后手动复制。");
}

function mobileImportView() {
  const boot = state.boot;
  const account = boot.selected_account;
  const standalone = state.standalone;
  const captureEnabled = standalone && state.captureAvailable;
  const captureCard = captureEnabled ? `<section class="card mobile-import-card capture-card" aria-labelledby="capture-title">
      <div class="card-head"><h2 id="capture-title">自动捕获官方链接</h2><span class="badge-gold">免断网</span></div>
      <p class="card-desc">点下方按钮开启本机捕获，会<strong>自动选择《白银之城》</strong>（找不到时再从列表选），不用断开 Wi-Fi。开启后请切回游戏<strong>重新进入</strong>「破幕记录」，复制这次新出现的错误页文字，回来后会提取官方链接并导入。一次导入完成后自动捕获仍会继续，无需重新开启 VPN，可连续导入；不需要时可在下方或通知栏停止。开启前剪贴板里的旧错误页不会被读取。如果没有自动捕获，请立刻手动粘贴：链接有效期很短，操作一定要快。</p>
      <div id="capture-live" aria-live="polite">${captureStatusView()}</div>
    </section>` : "";
  return `
  <div class="page-head mobile-page-head"><div><span class="section-label">${standalone ? "手机独立版 · 本机账簿" : "手机端 · 局域网导入"}</span><h1>导入数据</h1><p>${standalone ? "选择官方记录链接或备份文件，把破幕抽卡记录导入这台手机上的破幕观测站。" : "选择官方记录链接或备份文件，把破幕抽卡记录导入电脑上的破幕观测站。"}</p></div></div>
  <div class="mobile-import-stack">
    ${captureCard}
    <section class="card mobile-import-card" aria-labelledby="mobile-link-title">
      <div class="card-head"><h2 id="mobile-link-title">${captureEnabled ? "手动粘贴官方记录" : "官方记录链接"}</h2>${captureEnabled ? '<span class="card-meta">备用</span>' : '<span class="badge-gold">推荐</span>'}</div>
      <p class="card-desc">${captureEnabled ? "自动捕获未开启或没有自动捕获时，请立刻粘贴本次新获取的官方记录 URL，或重新进入游戏后复制的整段错误页文字；观测站会提取其中的官方链接。链接有效期很短，手动粘贴一定要快。" : `手机端打开游戏进入破幕记录，断开网络，刷新页面，复制 URL 官方记录链接，然后粘贴到这里。${standalone ? "本机会读取记录页并生成账簿。" : "电脑端会读取记录页并生成账簿。"}`}</p>
      <label class="mobile-field-label" for="link-input">破幕记录链接</label>
      <textarea id="link-input" class="control paste-area mobile-link-input" spellcheck="false" autocomplete="off" autocapitalize="off" inputmode="url" placeholder="https://… 粘贴游戏「破幕记录」的完整链接" aria-label="官方破幕记录链接"></textarea>
      <div id="link-error" class="inline-error" role="alert" hidden></div>
      <button type="button" class="btn btn-gold btn-wide btn-mobile-primary" data-action="import-link">${icon("arrowRight")}从链接导入记录</button>
      <p class="small-note">链接只用于本次读取，不会保存或写入备份。链接有效期很短，若提示凭证失效：请完全退出并重新打开游戏，再进入「破幕记录」取得新链接并立即重试；不要重复使用或刷新之前的错误页。</p>
    </section>
    <div class="mobile-or"><span>或</span></div>
    <section class="card mobile-import-card" aria-labelledby="mobile-file-title">
      <div class="card-head"><h2 id="mobile-file-title">上传 CSV / JSON 备份</h2><span class="card-meta">本机文件</span></div>
      <p class="card-desc">从手机的文件、下载或聊天记录里，选择破幕观测站导出的 CSV / JSON 备份。导入会保存为独立的本地账簿，不覆盖其他账簿。</p>
      <button type="button" class="btn btn-outline btn-wide btn-mobile-primary" data-action="choose-import-file">${icon("file")}选择备份文件</button>
      <p class="small-note">支持不超过 26 MB 的 CSV / JSON 文件，UTF-8、GBK 或 UTF-16 编码均可识别。</p>
    </section>
      ${account ? `<section class="card mobile-import-card mobile-account-card" aria-labelledby="mobile-account-title">
      <div class="card-head"><h2 id="mobile-account-title">当前账簿</h2><span class="card-meta">${esc(account.label)}</span></div>
      <p class="card-desc">已有 ${int(account.pull_count)} 条记录、五星 ${int(account.gold_count)} 条。可导出到手机备份，或返回「数据总览」查看分析。</p>
      <div class="manage-actions">
        <button type="button" class="btn btn-outline btn-sm" data-action="export-csv">${icon("download")}导出 CSV</button>
        <button type="button" class="btn btn-outline btn-sm" data-action="export-json">${icon("file")}导出 JSON</button>
      </div>
      <p class="small-note">导出只包含抽卡记录和分析摘要，不含链接、票据、令牌或剪贴板原文。</p>
    </section>` : ""}
    <p class="mobile-privacy">${icon("shield")}<span>${standalone ? (captureEnabled ? "导入结果只保存在这台手机上。除读取你提供的官方记录链接外，不需要电脑；自动捕获只作用于所选游戏，不改系统设置。卸载应用或清除应用数据会移除账簿，请及时导出备份。" : "导入结果只保存在这台手机上。除读取你粘贴的官方记录链接外，不需要电脑或网络服务；卸载应用或清除应用数据会移除账簿，请及时导出备份。") : "导入结果直接保存在电脑上。这是电脑上的破幕观测站通过同一局域网提供的页面，用完后请关闭手机页面；下次需要重新扫码。"}</span></p>
  </div>`;
}

function captureStatusView() {
  const capture = state.capture || {};
  const active = Boolean(capture.active);
  const starting = Boolean(capture.starting);
  const label = esc(capture.label || "");
  const status = active
    ? `<div class="capture-running">${icon("shield")}<div><strong>自动捕获运行中${label ? ` · ${label}` : ""}</strong><span>现在切回游戏，重新进入「破幕记录」；出现无法连接提示后，全选并复制这次新出现的错误页文字，再立刻回到这里。没有自动捕获时，请马上在下方手动粘贴并导入，拖久链接会失效。开启前的旧剪贴板和旧错误页不会使用。离开本应用或完成导入后捕获仍会继续，不需要重新开启 VPN，可连续导入；可在通知栏或这里停止。</span></div></div>`
    : starting
      ? `<div class="capture-starting"><span class="capture-spinner" aria-hidden="true"></span><div><strong>正在开启自动捕获…</strong><span>请留意系统弹出的本机 VPN 授权提示。</span></div></div>`
      : "";
  const error = capture.lastError ? `<div class="inline-error capture-error" role="alert">${esc(capture.lastError)}</div>` : "";
  const urgency = `<div class="capture-urgency" role="note">${icon("warning")}<div><strong>时间很紧：没有自动捕获，就立刻手动粘贴</strong><span>复制完错误页文字后，如果没有自动捕获，请马上回到破幕观测站，将文字粘贴到下方「手动粘贴官方记录」并导入。整个过程一定要快，链接有效期很短，拖久了 URL 会失效，只能彻底退出并重开游戏后重新获取。</span></div></div>`;
  const action = active
    ? `<button type="button" class="btn btn-outline btn-wide btn-mobile-primary" data-action="capture-stop">${icon("close")}停止自动捕获</button>`
    : `<button type="button" class="btn btn-gold btn-wide btn-mobile-primary" data-action="capture-start"${starting ? " disabled" : ""}>${icon("shield")}${starting ? "正在开启…" : "开启自动捕获"}</button>`;
  return `${status}${error}${urgency}
    <ol class="capture-steps">
      <li><b>1</b><span>先关闭之前打开过的错误页；如游戏仍保留旧页面，请彻底退出后重开。点下方「开启自动捕获」，会自动选择《白银之城》（找不到时再从列表选）并请求系统权限；首次使用请允许“本机 VPN”和通知权限。</span></li>
      <li><b>2</b><span>切回游戏，重新进入「破幕记录」让游戏生成一条新链接；等待无法连接提示，不要刷新开启前的旧错误页。</span></li>
      <li><b>3</b><span>全选并复制这次新出现的错误页文字，立刻切回破幕观测站：正常情况下会自动清洗并导入；导入完成后自动捕获仍会继续，可重复获取下一条记录，无需重新开启 VPN。如果没有自动捕获，马上把文字粘贴到下方手动导入，不要等待，链接很快就会失效。</span></li>
    </ol>
    ${action}
    <p class="small-note capture-privacy">${icon("shield")}<span>仅在所选游戏查询破幕记录官方域名时拦截，其他域名和其他应用正常联网。不改系统 hosts 或代理，不读取 HTTPS 内容；捕获到的文字只存在内存中，不写入账簿或备份。</span></p>`;
}

function captureSignature(capture) {
  const value = capture || {};
  return JSON.stringify([Boolean(value.active), Boolean(value.starting), value.label || "", value.lastError || ""]);
}

function updateCaptureLive() {
  const host = document.getElementById("capture-live");
  if (!host) return;
  const key = captureSignature(state.capture);
  if (key === captureRenderKey) return;
  captureRenderKey = key;
  host.innerHTML = captureStatusView();
}

async function pollCaptureState() {
  if (!state.captureAvailable || capturePollInFlight || state.fatal) return;
  capturePollInFlight = true;
  try {
    const raw = window.PomuNative.captureState();
    const next = typeof raw === "string" ? JSON.parse(raw) : raw;
    if (!next || typeof next !== "object") return;
    state.capture = {
      active: Boolean(next.active),
      starting: Boolean(next.starting),
      label: typeof next.label === "string" ? next.label : "",
      pendingId: Number(next.pendingId) || 0,
      lastError: typeof next.lastError === "string" ? next.lastError : "",
    };
    updateCaptureLive();
    if (next.active && Number(next.pendingId) > 0 && !state.busy && state.boot && !document.hidden) {
      const rawPending = window.PomuNative.consumeCapturedText();
      const item = typeof rawPending === "string" ? JSON.parse(rawPending) : rawPending;
      if (item && item.id && typeof item.text === "string" && item.text.trim()) {
        await importCapturedText(item.text);
      }
    }
  } catch (error) {
    // 原生桥暂不可用时保留手工粘贴和备份文件入口。
  } finally {
    capturePollInFlight = false;
  }
}

function startCapturePolling() {
  if (!state.captureAvailable || state.captureTimer) return;
  state.captureTimer = window.setInterval(() => {
    if (!document.hidden) pollCaptureState();
  }, 650);
  pollCaptureState();
}

async function importCapturedText(text) {
  if (state.busy || state.fatal || !state.boot) return;
  if (state.view !== "import") {
    state.view = "import";
    render();
  }
  const input = document.getElementById("link-input");
  if (!input) return;
  input.value = text;
  toast("已收到本次错误页文字", "info", "正在校验并导入新复制的文字…");
  await submitLink();
}

/* ---------- 请求与交互 ---------- */
async function api(path, options = {}) {
  let response;
  try {
    response = await fetch(path, { ...options, headers: { "Content-Type": "application/json", ...(options.headers || {}) } });
  } catch (cause) {
    throw { message: "无法连接到本地工具服务。", hint: "请确认破幕观测站仍在运行，然后重试。" };
  }
  let data = null;
  try { data = await response.json(); } catch (cause) { /* 非 JSON 响应按通用错误处理 */ }
  if (!response.ok || !data || data.ok === false) {
    const error = data?.error || {};
    throw { message: error.message || `请求没有成功（HTTP ${response.status}）。`, hint: error.hint || "", code: error.code || "http_error" };
  }
  return data;
}

function showBusy(title, note) {
  document.getElementById("overlay-root").innerHTML = `<div class="overlay" role="status" aria-live="assertive"><div class="busy-card"><div class="spinner"></div><h3>${esc(title)}</h3><p>${esc(note)}</p></div></div>`;
}
function hideBusy() { document.getElementById("overlay-root").innerHTML = ""; }

function toast(message, type = "info", hint = "") {
  const root = document.getElementById("toast-root");
  const iconName = type === "error" ? "warning" : type === "success" ? "check" : "info";
  const node = document.createElement("div");
  node.className = `toast ${type}`;
  node.setAttribute("role", type === "error" ? "alert" : "status");
  node.innerHTML = `${icon(iconName, "toast-icon")}<div><strong>${esc(message)}</strong>${hint ? `<small>${esc(hint)}</small>` : ""}</div>`;
  root.appendChild(node);
  const life = type === "error" ? 7000 : 4400;
  window.setTimeout(() => { node.classList.add("leaving"); window.setTimeout(() => node.remove(), 260); }, life);
}
function linkError(message, hint = "") {
  const box = document.getElementById("link-error");
  if (box) { box.hidden = false; box.innerHTML = `${esc(message)}${hint ? `<br>${esc(hint)}` : ""}`; }
  toast(message, "error", hint);
}

/* ---------- 剪贴板收集：只在本页轮询本机 ---------- */
function stopClipboardPolling() {
  if (state.clipboardTimer) {
    window.clearInterval(state.clipboardTimer);
    state.clipboardTimer = null;
  }
}

function syncClipboardPolling() {
  if (!state.mobile && state.view === "import" && !state.fatal && !state.busy) {
    if (!state.clipboardTimer) {
      state.clipboardTimer = window.setInterval(() => {
        if (!document.hidden) refreshClipboard();
      }, 650);
      refreshClipboard();
    }
  } else {
    stopClipboardPolling();
  }
}

function updateClipboardLive(snapshot) {
  const signature = JSON.stringify(snapshot);
  if (signature === state.clipboardSignature) return;
  state.clipboardSignature = signature;
  const live = document.getElementById("clipboard-live");
  if (live) live.innerHTML = clipboardPanel(snapshot, state.boot?.rules || []);
}

async function refreshClipboard() {
  if (state.view !== "import" || state.busy || state.fatal || clipboardInFlight) return;
  const seq = ++state.clipboardSeq;
  clipboardInFlight = true;
  try {
    const data = await api("/api/clipboard/status");
    if (seq !== state.clipboardSeq || state.view !== "import" || state.busy) return;
    state.clipboard = data;
    updateClipboardLive(data);
  } catch (error) {
    if (seq !== state.clipboardSeq || state.view !== "import" || state.busy) return;
    const snapshot = {
      series: state.clipboard?.series || [], ready: false,
      last_event: { kind: "error", message: error.message || "读取剪贴板收集状态失败。", hint: error.hint || "请确认破幕观测站仍在运行。", at: "" },
    };
    state.clipboard = snapshot;
    updateClipboardLive(snapshot);
  } finally {
    if (seq === state.clipboardSeq) clipboardInFlight = false;
  }
}

async function captureClipboard() {
  if (state.busy || state.view !== "import") return;
  const seq = ++state.clipboardSeq;
  clipboardInFlight = true;
  try {
    const data = await api("/api/clipboard/capture", { method: "POST", body: "{}" });
    if (seq !== state.clipboardSeq || state.view !== "import") return;
    state.clipboard = data;
    updateClipboardLive(data);
    if (data.result === "duplicate") {
      toast("这一页已经收录过了", "info", "请翻到下一页，再按 Ctrl+A、Ctrl+C。");
    } else if (data.result === "complete") {
      toast("这一类已经收齐", "success", "可以导入已收齐的记录，也可以继续复制其他类型。");
    } else if (data.result === "reset") {
      toast(data.last_event?.message || "已重新开始收集", "info", data.last_event?.hint || "请从第 1 页开始逐页复制。");
    } else if (data.result === "page_added") {
      toast("已收录当前页", "success", data.ready ? "已有收齐的类型，可以导入。" : "请翻到下一页继续复制。");
    } else {
      toast("已读取剪贴板", "info", data.last_event?.message || "页面内容没有变化。");
    }
  } catch (error) {
    if (seq !== state.clipboardSeq || state.view !== "import") return;
    toast(error.message || "没有从剪贴板读到游戏记录页。", "error", error.hint || "请先在游戏「破幕记录」里按 Ctrl+A、Ctrl+C，再回到这里重试。");
  } finally {
    if (seq === state.clipboardSeq) clipboardInFlight = false;
  }
}

async function resetClipboard() {
  if (state.busy || state.view !== "import") return;
  if (!window.confirm("清空本次尚未导入的剪贴板收集进度？\n\n不会影响已经保存的账簿。")) return;
  const seq = ++state.clipboardSeq;
  clipboardInFlight = true;
  try {
    const data = await api("/api/clipboard/reset", { method: "POST", body: "{}" });
    if (seq !== state.clipboardSeq || state.view !== "import") return;
    state.clipboard = data;
    updateClipboardLive(data);
    toast("已清空收集进度", "info", "请从游戏「破幕记录」第 1 页重新开始复制。");
  } catch (error) {
    if (seq !== state.clipboardSeq || state.view !== "import") return;
    toast(error.message || "收集进度没有清空，请重试。", "error", error.hint || "");
  } finally {
    if (seq === state.clipboardSeq) clipboardInFlight = false;
  }
}

async function load(accountKey = state.selected, opts = {}) {
  try {
    const data = await api(`/api/bootstrap?account=${encodeURIComponent(accountKey || "")}`);
    if (data.selected_account?.account_key !== state.selected) state.poolTab = "";
    state.boot = data;
    state.selected = data.selected_account?.account_key || "";
    if (state.selected) localStorage.setItem("silver-ledger-account", state.selected);
    else localStorage.removeItem("silver-ledger-account");
    state.fatal = null;
    if (!data.selected_account && !["catalog", "import", "news", "about"].includes(state.view)) state.view = "overview";
    render();
    if (state.view === "history" && !opts.skipHistory) await loadHistory(true);
  } catch (error) {
    state.fatal = error;
    render();
  }
}

function directConsentGranted() {
  try { return localStorage.getItem(DIRECT_CONSENT_KEY) === "1"; } catch (error) { return false; }
}

function rememberDirectConsent() {
  try { localStorage.setItem(DIRECT_CONSENT_KEY, "1"); } catch (error) { /* 存储被禁用时仅本次同意 */ }
}

async function refreshDirectStatus() {
  if (state.busy) return;
  await load(state.selected);
  if (state.fatal) return;
  const direct = state.boot?.direct || {};
  toast(
    direct.ready ? "本机游戏登录已就绪" : "还没有找到本机游戏登录缓存",
    direct.ready ? "success" : "info",
    direct.message || "请启动游戏并登录后再试。",
  );
}

async function importDirect() {
  if (state.busy || state.view !== "import") return;
  const direct = state.boot?.direct || {};
  if (!direct.ready) {
    toast(
      direct.message || "本机游戏登录缓存尚未就绪。",
      "info",
      "请先启动游戏并登录，打开一次「破幕记录」，再点「重新检测」；也可以使用下方备用通道。",
    );
    return;
  }
  if (!directConsentGranted()) {
    const agreed = window.confirm(
      "一键读取将使用游戏在本机保存的登录缓存，并向官方记录接口顺序读取五个卡池。\n\n" +
      "登录凭证只用于本次请求的内存，不会保存到账簿、导出文件或日志；本工具不设置代理、不安装证书，也不会修改游戏。\n\n继续读取？",
    );
    if (!agreed) return;
    rememberDirectConsent();
  }
  state.busy = true;
  showBusy("正在读取破幕记录", "正在使用本机游戏登录并顺序读取五个官方卡池，请不要关闭游戏或退出登录。");
  try {
    const result = await api("/api/import/direct", { method: "POST", body: "{}" });
    await finishImport(result);
  } catch (error) {
    toast(
      error.message || "一键读取没有成功，没有写入任何数据。",
      "error",
      error.hint || "请先启动游戏并登录，打开一次「破幕记录」后重试；也可以改用下方备用通道。",
    );
  } finally {
    state.busy = false;
    hideBusy();
    if (state.view === "import") syncClipboardPolling();
  }
}

async function importCache() {
  if (state.busy) return;
  state.busy = true;
  showBusy("正在读取游戏缓存", "正在查找并读取最近六个月的破幕记录。");
  try {
    const result = await api("/api/import/cache", { method: "POST", body: "{}" });
    await finishImport(result);
  } catch (error) {
    toast(error.message || "导入没有成功，未写入任何数据。", "error", error.hint || "");
  } finally {
    state.busy = false;
    hideBusy();
  }
}

async function importClipboard() {
  if (state.busy) return;
  state.busy = true;
  const seq = ++state.clipboardSeq;
  clipboardInFlight = true;
  showBusy("正在导入记录", "正在合并已收齐的页面并重新统计。");
  try {
    const result = await api("/api/clipboard/import", { method: "POST", body: "{}" });
    await finishImport(result);
  } catch (error) {
    toast(error.message || "导入没有成功，没有写入任何数据。", "error", error.hint || "");
  } finally {
    state.busy = false;
    if (seq === state.clipboardSeq) clipboardInFlight = false;
    hideBusy();
    if (state.view === "import") syncClipboardPolling();
  }
}

const MAX_IMPORT_FILE_BYTES = 26 * 1024 * 1024;

function decodeImportBytes(buffer) {
  const bytes = new Uint8Array(buffer);
  if (bytes.length >= 2 && bytes[0] === 0xff && bytes[1] === 0xfe) {
    return new TextDecoder("utf-16le").decode(bytes.subarray(2));
  }
  if (bytes.length >= 2 && bytes[0] === 0xfe && bytes[1] === 0xff) {
    return new TextDecoder("utf-16be").decode(bytes.subarray(2));
  }
  try {
    return new TextDecoder("utf-8", { fatal: true }).decode(bytes);
  } catch (error) {
    // Excel 在部分中文 Windows 上默认另存为 GBK/GB18030 CSV。
    return new TextDecoder("gb18030", { fatal: true }).decode(bytes);
  }
}

async function importLedgerFile(file) {
  if (state.busy || !file) return;
  if (!/\.(?:csv|json)$/i.test(file.name)) {
    toast("仅支持导入 CSV 或 JSON 文件", "error", "请选择由破幕观测站导出的 .csv 或 .json 备份。");
    return;
  }
  if (file.size > MAX_IMPORT_FILE_BYTES) {
    toast("文件过大，无法导入", "error", "请选择由破幕观测站导出的记录备份。");
    return;
  }
  state.busy = true;
  try {
    let text;
    try {
      const buffer = await file.arrayBuffer();
      text = decodeImportBytes(buffer).replace(/^\uFEFF/, "");
    } catch (error) {
      toast("无法读取这个文件", "error", "请选择 UTF-8 或 GBK 编码的 CSV / JSON 文件。");
      return;
    }
    if (!text.trim()) {
      toast("文件是空的", "error", "请选择由破幕观测站导出的记录备份。");
      return;
    }
    showBusy("正在导入账簿文件", "正在校验抽卡记录并重新统计；文件只在本机处理。");
    const result = await api("/api/import/file", {
      method: "POST",
      body: JSON.stringify({ filename: file.name, content: text }),
    });
    await finishImport(result);
  } catch (error) {
    toast(error.message || "文件没有导入成功，未写入任何数据。", "error", error.hint || "");
  } finally {
    state.busy = false;
    hideBusy();
  }
}

async function finishImport(result) {
  state.selected = result.account_key;
  state.poolTab = "";
  localStorage.setItem("silver-ledger-account", result.account_key);
  state.view = "overview";
  resetHistory();
  await load(result.account_key);
  const note = result.note ? `${result.note}` : "";
  const captureNote = state.captureAvailable && state.capture?.active
    ? " 自动捕获仍在运行，无需重新开启 VPN；不需要时可在通知栏或「导入数据」里停止。"
    : "";
  if (result.source === "clipboard") {
    const imported = result.imported_pull_count ?? result.pull_count;
    const importedGold = result.imported_gold_count ?? result.gold_count;
    toast(
      `已导入 ${int(imported)} 抽记录`,
      "success",
      `本次读取 ${int(result.pages)} 页，其中五星 ${int(importedGold)} 条；当前账簿共 ${int(result.pull_count)} 抽、五星 ${int(result.gold_count)} 条。${note}${captureNote}`,
    );
  } else if (result.source === "file") {
    const format = String(result.format || "").toUpperCase();
    toast(
      result.replaced ? `已重新导入 ${int(result.pull_count)} 抽记录` : `已导入 ${int(result.pull_count)} 抽记录`,
      "success",
      `来自 ${format} 文件「${result.filename || ""}」；当前账簿共 ${int(result.pull_count)} 抽、五星 ${int(result.gold_count)} 条。${captureNote}`,
    );
  } else if (result.source === "direct") {
    toast(
      `已读取 ${int(result.pull_count)} 抽记录`,
      "success",
      `来自五个官方卡池，共 ${int(result.pages)} 页，其中五星 ${int(result.gold_count)} 条。${note}${captureNote}`,
    );
  } else {
    const imported = result.imported_pull_count ?? result.pull_count;
    const importedGold = result.imported_gold_count ?? result.gold_count;
    const detail = result.imported_pull_count != null
      ? `本次读取 ${int(result.pages)} 页，其中五星 ${int(importedGold)} 条；当前账簿共 ${int(result.pull_count)} 抽、五星 ${int(result.gold_count)} 条。${note}${captureNote}`
      : `其中五星记录 ${int(result.gold_count)} 条，来自 ${int(result.pages)} 页记录。${note}${captureNote}`;
    toast(`已导入 ${int(imported)} 抽记录`, "success", detail);
  }
}

async function submitLink() {
  if (state.busy) return;
  const input = document.getElementById("link-input");
  const box = document.getElementById("link-error");
  if (!input) return;
  const link = input.value.trim();
  if (!link) {
    linkError(
      state.mobile ? "请先粘贴游戏官方破幕记录的完整链接。" : "请先粘贴官方破幕记录临时链接。",
      state.mobile ? "在手机游戏「破幕记录」里打开记录页，复制错误页文字或地址栏的完整 URL 后再试。" : "也可以改用上方的一键读取，或在游戏里复制记录页后用剪贴板导入。",
    );
    return;
  }
  input.value = "";
  if (box) box.hidden = true;
  state.busy = true;
  showBusy("正在验证链接", "正在通过官方记录页读取分页。若官方服务繁忙，会自动等待并重试，请保持页面打开。链接只存在于本次请求的内存中，不会保存。");
  try {
    const result = await api("/api/import/link", { method: "POST", body: JSON.stringify({ link }) });
    await finishImport(result);
  } catch (error) {
    linkError(error.message || "这条链接没有导入成功，本次未写入任何数据。", error.hint || "");
  } finally {
    state.busy = false;
    hideBusy();
  }
}

async function deleteCurrent() {
  if (state.busy) return;
  const account = state.boot?.selected_account;
  if (!account) return;
  const message = `移除本地账簿「${account.label}」及已保存的 ${int(account.pull_count)} 条记录？\n\n这不会删除游戏里的记录。之后可以重新导入最近六个月的记录，但本地分析会先清空。`;
  if (!window.confirm(message)) return;
  state.busy = true;
  try {
    await api("/api/account/delete", { method: "POST", body: JSON.stringify({ account_key: account.account_key }) });
    state.selected = "";
    state.poolTab = "";
    localStorage.removeItem("silver-ledger-account");
    state.view = "overview";
    resetHistory();
    await load("");
    toast("本地账簿已移除", "success");
  } catch (error) {
    toast(error.message || "移除失败，请重试。", "error", error.hint || "");
  } finally {
    state.busy = false;
  }
}

async function saveCachePath() {
  if (state.busy) return;
  const input = document.getElementById("cache-path-input");
  if (!input) return;
  state.busy = true;
  try {
    await api("/api/settings", { method: "POST", body: JSON.stringify({ cache_dir: input.value.trim() }) });
    await load(state.selected, { skipHistory: true });
    toast("缓存位置已保存", "success");
  } catch (error) {
    toast(error.message || "路径没有保存成功。", "error", error.hint || "");
  } finally {
    state.busy = false;
  }
}

async function refreshCache() {
  if (state.busy) return;
  await load(state.selected, { skipHistory: true });
  if (!state.fatal) toast("已重新检测缓存", "info", state.boot?.cache?.message || "");
}

function exportCurrent(format) {
  const account = state.boot?.selected_account;
  if (!account) return;
  if (state.standalone) {
    try {
      window.PomuNative.exportLedger(account.account_key, format);
      toast(format === "csv" ? "正在准备导出全部抽卡记录 CSV" : "正在准备导出 JSON 账簿", "info", "准备好后请选择要保存到的位置。导出文件不包含链接、票据或令牌。");
    } catch (error) {
      toast("无法启动导出，请稍后重试。", "error");
    }
    return;
  }
  const anchor = document.createElement("a");
  anchor.href = `/api/export?account=${encodeURIComponent(account.account_key)}&format=${format}`;
  anchor.download = "";
  document.body.appendChild(anchor);
  anchor.click();
  anchor.remove();
  toast(format === "csv" ? "正在导出全部抽卡记录 CSV" : "正在导出 JSON 账簿", "info", "导出文件不包含链接、票据或令牌。");
}

function goView(view) {
  if (!["overview", "history", "catalog", "import", "news", "about"].includes(view)) return;
  if (view === "history" && !state.boot?.selected_account) view = "overview";
  if (state.motivePreview !== null) closeMotiveDetail(false);
  if (state.newsPreview !== null) closeNewsLightbox(false);
  if (state.analysisOpen) closeAnalysisSheet(false);
  historyRequestSeq += 1;
  state.view = view;
  window.scrollTo({ top: 0, behavior: "auto" });
  if (view === "history") {
    resetHistory();
    loadHistory(true);
  } else {
    state.history.loading = false;
    render();
  }
}

async function selectAccount(key) {
  if (!key || key === state.selected) return;
  state.selected = key;
  state.poolTab = "";
  localStorage.setItem("silver-ledger-account", key);
  state.view = "overview";
  resetHistory();
  window.scrollTo({ top: 0, behavior: "auto" });
  await load(key);
}

async function loadHistory(reset) {
  const boot = state.boot;
  if (!boot?.selected_account || state.view !== "history") return;
  const h = state.history;
  if (reset) h.offset = 0;
  const seq = ++historyRequestSeq;
  h.loading = true;
  h.error = null;
  render();
  if (reset) window.scrollTo({ top: 0, behavior: "auto" });
  const params = new URLSearchParams({
    account: state.selected, scope: h.scope, pool_type: h.pool,
    limit: String(h.limit), offset: String(h.offset),
  });
  try {
    const data = await api(`/api/records?${params.toString()}`);
    if (seq !== historyRequestSeq || state.view !== "history") return;
    h.items = data.items;
    h.total = data.total;
    h.banners = data.banners || [];
    h.loading = false;
    render();
  } catch (error) {
    if (seq !== historyRequestSeq || state.view !== "history") return;
    h.loading = false;
    h.error = error;
    render();
  }
}

/* ---------- 事件 ---------- */
document.addEventListener("click", async (event) => {
  const target = event.target.closest("[data-view], [data-action]");
  if (!target) return;
  if (target.dataset.view) {
    const view = target.dataset.view;
    if (view === "history" && !state.boot?.selected_account) return;
    if (state.busy) return;
    goView(view);
    return;
  }
  const action = target.dataset.action;
  if (state.busy && !["reload-app"].includes(action)) return;
  if (action === "reload-app") { window.location.reload(); return; }
  if (action === "open-news-image") {
    const index = Number(target.dataset.newsIndex);
    if (Number.isInteger(index)) openNewsImage(index);
    return;
  }
  if (action === "close-news-image") { closeNewsLightbox(); return; }
  if (action === "open-motive") {
    if (state.view !== "catalog" || state.catalogTab !== "weapons") return;
    openMotiveDetail(target.dataset.motive || "");
    return;
  }
  if (action === "close-motive-detail") { closeMotiveDetail(); return; }
  if (action === "generate-analysis") { openAnalysisSheet(); return; }
  if (action === "close-analysis-sheet") { closeAnalysisSheet(); return; }
  if (action === "download-analysis-image") { downloadAnalysisImage(); return; }
  if (action === "check-updates") { await checkUpdates(true); return; }
  if (action === "dismiss-update-banner") {
    state.updateBannerDismissedVersion = state.boot?.update?.manifest?.version || "";
    render();
    return;
  }
  if (action === "pool-tab") {
    if (state.view !== "overview") return;
    state.poolTab = target.dataset.pool || "";
    const y = window.scrollY;
    render();
    window.scrollTo(0, y);
    return;
  }
  if (action === "catalog-tab") {
    if (state.view !== "catalog") return;
    const category = target.dataset.catalogTab || "";
    if (!["characters", "weapons"].includes(category) || category === state.catalogTab) return;
    state.catalogTab = category;
    const y = window.scrollY;
    render();
    window.scrollTo(0, y);
    return;
  }
  if (action === "capture-clipboard") { await captureClipboard(); return; }
  if (action === "import-direct") { await importDirect(); return; }
  if (action === "refresh-direct") { await refreshDirectStatus(); return; }
  if (action === "reset-clipboard") { await resetClipboard(); return; }
  if (action === "import-clipboard") { await importClipboard(); return; }
  if (action === "choose-import-file") {
    const input = document.getElementById("ledger-import-file");
    if (input) { input.value = ""; input.click(); }
    return;
  }
  if (action === "capture-start") {
    try {
      window.PomuNative.chooseCaptureApp();
    } catch (error) {
      toast("无法开启自动捕获", "error", "请重新打开应用后重试。");
    }
    return;
  }
  if (action === "capture-stop") {
    try { window.PomuNative.stopCapture(); } catch (error) { /* 下次轮询会同步状态 */ }
    return;
  }
  if (action === "import-cache") { await importCache(); return; }
  if (action === "import-link") { await submitLink(); return; }
  if (action === "refresh-mobile-access") { await refreshMobileAccess(); return; }
  if (action === "rotate-mobile-link") { await rotateMobileLink(); return; }
  if (action === "copy-mobile-link") { await copyMobileLink(target.dataset.url || ""); return; }
  if (action === "delete-current") { await deleteCurrent(); return; }
  if (action === "save-cache-path") { await saveCachePath(); return; }
  if (action === "refresh-cache") { await refreshCache(); return; }
  if (action === "export-csv") { exportCurrent("csv"); return; }
  if (action === "export-json") { exportCurrent("json"); return; }
  if (action === "history-page") {
    if (state.view !== "history") return;
    const page = Number(target.dataset.page);
    if (!Number.isInteger(page) || page < 1) return;
    state.history.offset = (page - 1) * state.history.limit;
    await loadHistory(false);
    return;
  }
  if (action === "history-retry") { await loadHistory(true); return; }
});

document.addEventListener("keydown", (event) => {
  if (state.newsPreview === null && state.motivePreview === null && !state.analysisOpen) return;
  if (event.key === "Escape") {
    event.preventDefault();
    if (state.newsPreview !== null) closeNewsLightbox();
    else if (state.motivePreview !== null) closeMotiveDetail();
    else closeAnalysisSheet();
    return;
  }
  if (event.key !== "Tab") return;
  const root = document.getElementById("overlay-root");
  if (!root) return;
  const focusable = Array.from(root.querySelectorAll('a[href], button:not([disabled])'));
  if (!focusable.length) return;
  const first = focusable[0];
  const last = focusable[focusable.length - 1];
  if (!root.contains(document.activeElement)) { event.preventDefault(); first.focus(); return; }
  if (event.shiftKey && document.activeElement === first) { event.preventDefault(); last.focus(); }
  else if (!event.shiftKey && document.activeElement === last) { event.preventDefault(); first.focus(); }
});

document.addEventListener("change", async (event) => {
  if (event.target.id === "ledger-import-file") {
    const file = event.target.files?.[0];
    event.target.value = "";
    if (file) await importLedgerFile(file);
    return;
  }
  if (event.target.id === "account-select") {
    if (state.busy) return;
    await selectAccount(event.target.value);
    return;
  }
  if (event.target.id === "update-auto-check") {
    await saveUpdateAuto(Boolean(event.target.checked));
    return;
  }
  if (event.target.id === "history-pool" && state.view === "history") {
    state.history.pool = event.target.value;
    state.history.offset = 0;
    await loadHistory(true);
  }
});

window.addEventListener("DOMContentLoaded", async () => {
  document.documentElement.classList.toggle("is-mobile", state.mobile);
  let remembered = "";
  try { remembered = localStorage.getItem("silver-ledger-account") || ""; } catch (error) { remembered = ""; }
  await load(remembered);
  if (!state.mobile) loadMobileAccess();
  if (updateSupported()) checkUpdates(false);
  if (state.captureAvailable) {
    startCapturePolling();
    document.addEventListener("visibilitychange", () => {
      if (!document.hidden) pollCaptureState();
    });
    window.addEventListener("focus", () => { pollCaptureState(); });
  }
});
