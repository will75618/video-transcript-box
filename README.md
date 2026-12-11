# 收藏级视频转录工具盒子

把视频、播客、录音转成可检索的 Markdown 逐字稿。全程本地运行，不消耗 API，不联网转录。

## 用法

```bash
# 链接或整段分享文案（B站 b23 短链、抖音文案都行）
./run.sh "【【AI 教学】十四】 https://bili2233.cn/NjeuVpb"

# 本地音频 / 视频
./run.sh -f ~/录音/访谈.mp3

# 自定义标题、保留中间音频
./run.sh "<链接>" -t "自定义标题" --keep-temp

# 同时生成 SRT 字幕（带时间码）
./run.sh "<链接>" --srt

# 逐字稿内嵌 [HH:MM:SS] 时间戳
./run.sh "<链接>" --ts
```

产物落在 `output/<id>.md`，带 frontmatter：

```yaml
---
title: "【AI 教学】十四：像老板一样，了解你手下的每一个模型"
source: https://www.bilibili.com/video/BV1na1kznE5T
bvid: BV1na1kznE5T
duration: 634.9s
transcribed: 2026-12-11 22:20
model: SenseVoiceSmall + fsmn-vad (FunASR, CPU)
chars: 3137
segments: 116
---
```

## 中文识别质量的五条硬指标

这五条已经写死在代码里，改动前先想清楚原因。`transcribe.py` 顶部有同样的说明。

| 项 | 代码里的值 | 不对会怎样 |
|---|---|---|
| 采样率 / 声道 | 16kHz 单声道，`audio.py` 强制转 | 效果直接崩，踩坑率最高 |
| `language` | 显式 `"zh"` | 用 `auto` 猜错语种，整篇乱 |
| `use_itn` | `True` | 没有标点、数字不规范，读起来像"不准" |
| `max_single_segment_time` | `30000` 毫秒（30 秒） | 设太大等于没切，模型严重退化 |
| 音频本身 | 无法控制 | 背景音乐、多人抢话、强口音是物理限制 |

同一段 10.5 分钟音频的实测对比：

| 喂法 | 字数 | 耗时 | 标点 | 质量 |
|---|---|---|---|---|
| 整段直喂 | 797 | 252 秒 | 无 | 串句、漏字 |
| 加 VAD 分段 | **3127** | **31.6 秒** | 有 | 通顺可读 |

## 环境

| 项 | 版本 | 备注 |
|---|---|---|
| Python | 3.14.4 | WSL Ubuntu 系统自带 |
| torch / torchaudio | 2.11.0+cpu | 必须成对锁版本，见 `requirements.txt` |
| funasr | 1.4.29 | 语音识别 |
| yt-dlp | 2026.12.06 | 下载 |
| ffmpeg | 8.0.1 | 系统层，`sudo apt install ffmpeg` |

首次搭建：

```bash
python3 -m venv .venv
.venv/bin/pip install torch==2.11.0 torchaudio==2.11.0 -f https://mirrors.aliyun.com/pytorch-wheels/cpu/
.venv/bin/pip install funasr yt-dlp
```

## 目录结构

```
video-transcript-box/
├── run.sh                 # 固定入口
├── vtbox/
│   ├── cli.py             # 命令行入口，串起全流程
│   ├── extract.py         # 从分享文案提取链接、展开短链
│   ├── download.py        # yt-dlp 封装（预留 cookies 通道）
│   ├── audio.py           # ffmpeg：探测 / 转 16k 单声道
│   ├── transcribe.py      # FunASR + VAD，五条参数在这里
│   ├── segments.py        # 字级时间戳聚合为句级分段
│   ├── render.py          # 输出 Markdown / SRT
│   └── paths.py           # 路径管理，兼容 PyInstaller
├── output/                # 产物（git 忽略）
├── temp/                  # 音频中间件（git 忽略）
└── requirements.txt
```

## 分段与时间戳

VAD 在识别时就把音频切成了段，`segments.py` 再按标点把字级时间戳聚合成句级段落。SenseVoice 开 `output_timestamp=True` 时返回的 `timestamp` 是字级（每字一条 30-60ms，长度与 `words` 相等），因此不依赖 `sentence_timestamp`（那个要配 punc_model，和 SenseVoice 自带标点冲突）。

- 默认输出：Markdown，每句一行
- `--ts`：每行加 `**[HH:MM:SS]**` 前缀
- `--srt`：额外生成标准 SRT 字幕（`HH:MM:SS,mmm --> ...`），可直接导入剪辑软件

## 已知限制

- **英文专名会按发音猜**。`deeps` → DeepSeek、`codeex` → Codex、`blnder` → Blender。中文语境下 SenseVoice 很准，英文专名是它的短板，目前没有自动修正，需要人工过稿。
- **断句偶有切错**。"打转"这种词可能被 VAD 从中间切开，变成"打。转"。
- **抖音需要 cookie**。风控严，`--cookies cookies.txt` 通道已留，未实测。
- **纯 CPU**。10.5 分钟音频约 32 秒（RTF 0.05），长音频线性增长。
- **无字幕来源时无法绕过 ASR**。B站多数视频没有 CC 字幕（本项目测的这个视频人工/自动字幕均为空），所以只能转音频。
- **打包 exe 未做**。代码已兼容 PyInstaller（`paths.py` 处理了 `sys._MEIPASS`），但 Windows 侧要另装一份依赖。
