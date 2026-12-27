# Kilo · MV 导演

**创作者 [Kilo · @kilo666aaa](https://github.com/kilo666aaa)**　｜　Codex Skill　｜　中文

一首歌到了手里，最先要做的决定往往是「这一次，观众应该看见什么？」

《天天》里，我让一个人走在雨中，把伞偏向空出来的半边。后来另一个人回到伞下，发现他淋湿了，把伞扶回中间。想念和回应，靠同一把伞的两次移动讲完。这里留下的是创作这部 MV 时学到的方法。换一首歌，主角也可能是呼吸、一次停顿、一束光，甚至一整座城市。

[打开技能](skills/kilo-mv-director/SKILL.md) · [复制分阶段提示词](docs/mv-prompts.md) · [读《天天》制作复盘](docs/tiantian.md) · [看工具和时间表用法](skills/kilo-mv-director/references/tools.md)

## 把一首歌交给它

安装后，附上你有权使用的录音，直接说下面任意一句。

> 用 $kilo-mv-director 带我把这首歌做成 MV。先听歌，给我几个真正不同的方向，选好再动手。

> 用 $kilo-mv-director 做一支 30 秒竖屏音乐短片。只能实拍，场地只有家里的厨房，不要人出镜。先做最容易失败的那个镜头。

> 这版动作像积木。用 $kilo-mv-director 只修第 42 秒到第 49 秒，保留音乐和风格。给我同速对照。

如果你只给了一首歌，技能会先确认用途。普通视频配乐、单独做封面、转写或转码按原需求处理。明确点名后直接从所需阶段开始。默认分步看结果，也可以说「直接推进，先让我看样片再铺全曲」。

## 什么时候值得用

| 眼前的难题 | 它会怎么做 |
|---|---|
| 只有歌，脑中没有画面 | 先定位声音变化，比较叙事、实拍、舞台、视觉实验等方向，解释推荐理由 |
| 画面很漂亮，一动就僵 | 先测试受力、接触、停顿和回应，关掉特效检查动作是否成立 |
| 三次副歌听起来很像 | 并排排演重复段，让同一件事换含义、发起者或结果 |
| 一条长片反复返工 | 先做最难段，随后用真实录音排全长动态分镜，通过精制样片再扩展 |
| 文件检测通过，手机上却看不清故事 | 把实际尺寸、观众第一眼看到什么和主观表演列为独立检查项 |

没有规定的画风、人数、故事结局、镜头数量或引擎。对于抽象器乐，可以用形态如何变化替代人物行为。已有项目从最近认可的样本继续。技能提供导演和制作工作流，最终能制作到哪一步取决于可用素材、拍摄条件和运行环境。

## 安装到 Codex

下载或克隆本仓库，把 [skills/kilo-mv-director](skills/kilo-mv-director) 整个文件夹放入个人技能目录。默认路径为 `~/.codex/skills/`，设置过 `CODEX_HOME` 时使用它下面的 `skills/`。安装后进入新会话，输入 `$kilo-mv-director` 检查是否能选到。已有同名版本时请先比较改动。

在 Windows PowerShell 中也可运行

```powershell
git clone https://github.com/kilo666aaa/kilo-mv-director.git
$homeDir = if ($env:CODEX_HOME) { $env:CODEX_HOME } else { Join-Path $HOME '.codex' }
$dest = Join-Path $homeDir 'skills/kilo-mv-director'
if (Test-Path -LiteralPath $dest) { throw '发现已安装版本，请先对比改动。' }
New-Item -ItemType Directory -Path (Split-Path -Parent $dest) -Force | Out-Null
Copy-Item -LiteralPath './kilo-mv-director/skills/kilo-mv-director' -Destination $dest -Recurse
```

## 可选本地工具

纯文本创作流程可以独立使用。附带的小工具通过 Python 3.10+、FFmpeg 和 ffprobe 在本地运行。不需要 Python 第三方包。以下命令从仓库根目录运行，录音和工作区放在仓库外。

```text
python skills/kilo-mv-director/scripts/mv.py init "../录音.wav" "../我的短片" --fps 30
```

按[填写示例](skills/kilo-mv-director/references/tools.md)准备镜头表和分镜图，再继续运行

```text
python skills/kilo-mv-director/scripts/mv.py check "../我的短片" --images
python skills/kilo-mv-director/scripts/mv.py animatic "../我的短片" "../预演.mp4" --size 960x540
python skills/kilo-mv-director/scripts/mv.py verify "../我的短片" "../预演.mp4" --decode
```

工具把静帧按指定时间排到原音轨上，供判断节奏使用，不会凭空生成角色动画。检查脚本和生成预演可用 `python -m unittest discover -s tests -v` 自测。测试只生成静音和纯色测试图。

## 关于创作与素材

流程设计、创作经验与案例整理归 Kilo（@kilo666aaa），由 Codex 辅助实现和测试。歌名与原唱仅用于讨论案例。此仓库只发布工作方法、代码、测试和文字复盘，不含原唱录音、完整歌词、成片、个人路径或制作工程。发布作品、清理工程与使用本技能是分别决定的事项。
