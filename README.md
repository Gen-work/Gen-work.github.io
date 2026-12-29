# Gen-work.github.io

[genn.work](https://genn.work) 的源码。培训时手写、在 AI 帮助下搭起来的工作展示站,纯静态 HTML / CSS / JS,无构建步骤。

## [随笔 · Essays](https://genn.work/#essays)

2026-12-30 · 电脑微信能发文字，图片却发不出去，缩略图也不显示？

[中文](https://genn.work/essays/wechat-images-windows/zh.html) · [日本語](https://genn.work/essays/wechat-images-windows/ja.html) · [English](https://genn.work/essays/wechat-images-windows/)

先分别试收缩略图、打开大图和发图，再核对微信是否连到已配置的本机代理。附一段只读的 PowerShell 检查和[项目实测](https://github.com/Gen-work/weixin-ipv4-windows/blob/main/docs/diagnosis.zh-CN.md)。

## Windows 音频排障 · Chrome low volume

- [Chrome 突然声音很小，音量合成器却是 100%，怎么办？](https://genn.work/chrome-volume/zh.html)
- [Chrome だけ音が小さい。音量ミキサーは 100% なのになぜ？](https://genn.work/chrome-volume/ja.html)
- [Why is Google Chrome suddenly so quiet at 100% volume on Windows?](https://genn.work/chrome-volume/)

如果网页视频和音乐都很轻，系统提示音却正常，可以先检查每个播放会话的声道增益。文中记录了 Codex 听写前后的音量变化，也说明了何时不应重置音量。

[Agent checklist and Python tool](chrome-volume/README.md) · Windows Core Audio `IChannelAudioVolume`, persistent audio ducking after dictation, −18 dB and −36 dB.

## 页面

| 文件 | 内容 |
|---|---|
| `index.html` | 首页、语言选择和随笔目录 `#essays` |
| `essays/wechat-images-windows/` | 第一篇随笔。英文、简体中文和日文各有独立的静态正文。 |
| `sitemap.xml` 与 `robots.txt` | 正式网址清单与站点地图入口。新增文章时同步更新首页、三个语言版本的互链和站点地图。 |
| `chrome-volume/` | Chrome 音量排障。三种语言分别使用静态页面，关闭 JavaScript 也能阅读及切换语言。 |
| `AboutMe.html` | 关于我。两个标签页:`#now`(现在)/ `#training`(培训时期的原版,逐字保留) |
| `MyWork.html` | 工作:`#labor`(工作经历阶段列表)→ `#projects`(ebidensu / Claude Usage Monitor / Commute Calibrator,含两个浏览器内小 demo) |
| `Hobby.html` | 爱好:视频、音游手元、翻译 |
| `ContactMe.html` | 联系方式 |
| `SideWork.html` | 旧地址,自动跳转到 `Hobby.html` |

## 结构

- `css/site.css`:全站唯一样式表(GitHub 风格浅色)。
- `js/motion.js`:Anime.js 4.5.0 渐进增强动效：四种字体依次入场、语言圆弧揭示、滚动显现、鼠标/键盘反馈及标签页切换。跟随系统减少动态效果，也可用页面底部按钮关闭并记住选择；关闭时撤销动画恢复原始样式。
- `js/vendor/`:固定版本的 Anime.js UMD 文件与 MIT 许可证，同站加载，无 CDN 运行依赖。
- `js/i18n.js`:中 / 日 / 英三语字典。缺少的键回退到英文。
- `js/site.js`:语言切换(记住选择、首次按浏览器语言、更新 `<html lang>`)、导航当前页、About 标签页、第三方嵌入「点击再加载」、二维码弹窗、demo。
- `Images/projects/`:从各项目仓库 README 复制的截图与动图(均为虚构数据 / 模拟页面)。

## i18n 用法

```html
<p data-i18n="about.now.p1"></p>          <!-- 纯文本 -->
<p data-i18n-html="about.now.p2"></p>     <!-- 含链接等 HTML -->
<div data-i18n-attr="aria-label:lang.label"></div>
```

技术名称、项目名不翻译;培训时期的简介原文保留英文并标注为历史版本。
