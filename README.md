# `world.execute(me);` — GPU Particle Anime MV

![Python](https://img.shields.io/badge/Python-3.10%2B-3776AB?logo=python&logoColor=white)
![OpenGL](https://img.shields.io/badge/OpenGL-3.3%20Core%20(ModernGL)-5586A4)
![Particles](https://img.shields.io/badge/GPU%20Particles-50%2C000%2B-ff2d55)
![License](https://img.shields.io/badge/License-MIT-2ea043)

一个基于 **Python + ModernGL (OpenGL 3.3)** 实时渲染的《`world.execute(me);`》（原曲：Mili）GPU 粒子动画 MV 引擎。  
全片 40 段歌词时间轴（`03:32`），以高对比度黑底虚拟校园、原生锐利数学/神经网络线框、层级化上半身粒子角色表演与 12 级彩超光谱故障后处理，支持**实时交互播放**与 **MP4 离线导出**。

---

## 视觉预览 / Previews

| 共振与自然眨眼 (`VIBRATIONS`) | 神经网络与克制舒展 (`STIMULATIONS`) |
| :---: | :---: |
| ![Vibrations Preview](docs/images/preview_vibrations.png) | ![Stimulations Preview](docs/images/preview_stimulations.png) |
| **系统隔离与节点删除 (`ISOLATION`)** | **第 12 次 `EXECUTION` 彩超光谱故障峰值** |
| ![Isolation Preview](docs/images/preview_isolation.png) | ![Execution Glitch Peak](docs/images/preview_execution_glitch.png) |

---

## 核心特性 / Features

- **50,000+ GPU 实时粒子物理**：OpenGL 3.3 Transform Feedback 双缓冲弹簧阻尼与无散度 Curl-Noise 流体场，所有场景与姿态切换均采用粒子解离与重组过渡。
- **层级化上半身角色表演引擎**：严格父子关节层级（脊柱 → 颈枢轴旋转 → 头局部眨眼/微眼神/口型呼吸/猫耳轻抖；肩关节 → 肘关节 75–80ms 末端跟随），内置 `cubic-bezier(0.4, 0, 0.2, 1)` 连续状态插值、`cubic-bezier(0.22, 1, 0.36, 1)` 克制缓出与背景视差平移。
- **歌词驱动的场景与情绪调色**：覆盖初始化、国际象棋神之手、3D 隐空间、几何浪漫、系统隔离删网、12 次 `execution` 处决、爱之心形流形过拟合与关机星尘尾声，各章节独立校准影调。
- **12 级彩超光谱色散故障管线（GLSL）**：结合镜头震动、7 采样定向色散运动模糊、多尺度横向信号撕裂、基于画面的扩散式 Datamosh 马赛克与蓝/青/洋红/绯红/琥珀 Color-Doppler 光谱色散；非故障段严格零色散，保证公式与神经网络原生锐利清晰。
- **实时音频同步与中文字幕**：自动分析 MP3 频谱（RMS / 低频 / 谱通量）锚定节拍；采用 Windows 系统 CJK 字体超采样渲染清晰右下角中文字幕；缺失音频时自动降级为静音计时模式。

---

## 快速开始 / Quick Start

### 环境要求
- **Python 3.10+**
- 支持 **OpenGL 3.3 Core Profile** 的显卡（推荐独立显卡，50,000 粒子可达 60–120 FPS）
- Windows 10/11（推荐，内置系统 CJK 字体与 MCI/Pygame 双音频后端）

### 1. 克隆仓库并安装依赖

```bash
git clone <your-repo-url>
cd world_execute_me
pip install -r requirements.txt
```

### 2. 准备音频文件（可选，强烈推荐）

由于版权原因，本仓库**不包含**商业歌曲 MP3 文件。请自行准备 Mili 的《`world.execute(me);`》正版音频，并放置于项目根目录，命名为以下任意一个：
- `world.execute(me);-Mili.mp3`
- `world_execute_me_audio_clean.mp3`

> 未放置 MP3 时，程序会自动提示并降级为静音计时模式正常运行。

### 3. 启动播放

```bash
python world_execute_me_gpu.py
```

Windows 用户也可直接双击根目录的 `start_gpu.bat` 启动。

---

## 交互快捷键与命令行参数 / Controls & CLI

| 按键 | 功能 |
| :---: | :--- |
| `Space` | 暂停 / 继续（音频与动画同步） |
| `←` / `→` | 跳转至上一句 / 下一句剧情并同步定位音频 |
| `R` | 从 `00:00` 重新播放 |
| `Q` / `Esc` | 退出程序 |

常用命令行选项：

```bash
# 自定义粒子数与窗口分辨率（如 1920x1080）
python world_execute_me_gpu.py --particles 50000 --width 1920 --height 1080

# 从指定秒数开始预览（例如第 12 次 execution 附近）
python world_execute_me_gpu.py --start 147.5

# 静音模式固定时刻截取单帧 PNG
python world_execute_me_gpu.py --silent --fixed-time 158.15 --test-frames 6 --screenshot glitch_peak.png

# 离线导出 1080p 60fps MP4 成片（需同目录音频与 imageio-ffmpeg）
python world_execute_me_gpu.py --export world_execute_me_1080p.mp4 --width 1920 --height 1080 --export-fps 60
```

---

## 项目结构 / Project Structure

```text
.
├── world_execute_me_gpu.py   # 主程序：OpenGL 3.3 粒子更新、点精灵渲染与 GLSL 彩超故障后处理
├── world_execute_me_4.py     # 40 段剧情时间轴、虚拟校园线框、终端 HUD 与中文字幕渲染
├── reference_cloud.py        # 层级化上半身点云引擎、眨眼/跟随/平移与章节情绪调色
├── spatial_targets.py        # 3D 隐空间、心形流形、神明羽翼与光环数学点云
├── gpu_support.py            # 后台目标点云线程与 MP3 频谱预分析缓存
├── audio_clock.py            # 音频同步时钟与多后端降级
├── beat_events.py            # 频谱通量节拍锚定（隔离删网 / 12x execution / 倒计时）
├── chess_scene.py            # 国际象棋棋盘与神之手交互镜头
├── scene_accents.py          # 场景前景矢量叠加（代码窗口、性别时钟、瞄准环等）
├── character_rig.py          # 关节辅助工具
├── movie_export.py           # FFmpeg 离线视频导出管线
├── playback_diagnostics.py   # 帧率调度与性能报告
├── test_gpu_mv.py            # 时间轴、音频时钟与点云回归测试
├── assets/                   # 角色半身 RGBA 动作参考素材与神之手贴图
├── 参考图/                    # 原始角色四表情参考图
├── docs/images/              # README 预览截图
├── requirements.txt          # Python 依赖清单
└── start_gpu.bat             # Windows 一键启动脚本
```

### 运行回归测试

```bash
python test_gpu_mv.py
```

---

## 版权与协议 / License & Credits

- 本项目源代码采用 [MIT License](LICENSE) 开源。
- 歌曲《`world.execute(me);`》及其歌词版权归 **Mili** 及相关版权方所有；本项目为非商业性质的粉丝同人编程视觉创作，不包含任何受版权保护的音频文件。
