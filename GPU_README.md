# GPU 粒子动画运行说明

这是 world.execute(me); 的 GPU 粒子版。程序由多个 Python 模块组成，原版 world_execute_me_4.py 保留。本轮修订直接更新现有模块与启动配置，不生成新的压缩包。

## 启动

推荐直接打开 `world_execute_me.code-workspace`，再在 VS Code 中点击 `world_execute_me_gpu.py` 的运行按钮。工作区把本项目指向上级 Python 目录共享的 `.venv`，不会改动其它项目的解释器设置。

如果 VS Code 仍使用旧解释器，在本项目窗口执行一次 `Python: Select Interpreter`，选择 `..\..\.venv\Scripts\python.exe`。共享环境现已包含 pygame、numpy、Pillow、imageio-ffmpeg、ModernGL 5.13.0 与 glcontext 3.1.0；GPU 两个包通过 CPython 3.14 x64 wheel 补齐，没有升级其它共享库。

手动启动方式：

    ..\..\.venv\Scripts\python.exe -m pip install moderngl==5.13.0
    ..\..\.venv\Scripts\python.exe world_execute_me_gpu.py

共享 `.venv` 不要重复安装整份 requirements 文件，以免改动其他项目正在使用的库版本。全新 Python 环境才使用 `python -m pip install -r requirements-gpu.txt`。

也可双击 `start_gpu.bat`。它优先调用共享 `.venv`，检查缺少的依赖后再启动；所有资源路径都相对于脚本目录，支持中文和空格。GPU 渲染需要 OpenGL 3.3。

## 操作与配置

Space 暂停/继续；左右方向键切上一/下一段并跳转音频；R 重播；Q/Esc 退出。歌曲结束后保留重播提示。音频缺失或后端/跳转失败时显示提示并降级静音计时。

默认 50000 粒子、1280×854。可配置：

    python world_execute_me_gpu.py --particles 30000 --width 960 --height 640
    python world_execute_me_gpu.py --bloom 0.55 --trail 0.4 --start 85.2

--silent 禁用播放但仍可分析同目录音频；--fixed-time 60 用于固定时间检查；--test-frames 120 --screenshot preview.png 用于实际 GPU 截图。

## 目录

- world_execute_me_gpu.py：主循环、GPU 双缓冲弹簧运动、点精灵、残影/辉光、图层合成。
- world_execute_me_4.py：原版，提供 40 段时间轴、校园与剧情线框。
- reference_cloud.py：四张原参考图和补绘动作的加权采样、猫耳俏皮表情源图、脸手保护、虚化粒子躯干。
- spatial_targets.py：隐空间、心形、神明光环/羽翼/权杖的数学点云。
- gpu_support.py：有界后台目标生成、MP3 真实 RMS/低频/谱通量预分析及缓存。
- audio_clock.py：音频时钟和失败降级。
- playback_diagnostics.py：帧节奏与可选运行报告。
- assets/：补绘张臂、伸手、自抱动作，以及 Tabby Cat 段落用的猫耳眨眼角色源图；均由内置 image_gen 生成并采样成点云，不作为背景贴图。
- 参考图/：原始四张角色 PNG，需保留。
- world_execute_me_audio_clean.mp3：首选音频；也支持 world.execute(me);-Mili.mp3。
- test_gpu_mv.py：时间轴、音频逻辑与点云有效性回归测试。
- requirements-gpu.txt / start_gpu.bat：依赖与启动入口。

## 可选验证命令

    python test_gpu_mv.py
    python world_execute_me_gpu.py --audit-dir audit_frames --width 960 --height 640
    python world_execute_me_gpu.py --run-seconds 216 --report playback_report.json

第一次音频分析会生成 .audio_features_*.npz。后台请求和结果队列均限制为 1，避免帧目标无限积压。诊断数据最多保留 220 个内存样本。

以下报告与成片是本轮修改前的历史结果，不能代表本轮源码。它们保留作参考，本轮没有重跑整曲或回归套件。

最新视觉修订：躯干采用连续的暗靛色渐变，抹去内部衣服/胸部明暗，不再进行矩形裁切或全角色散开；头发、脸和手臂保持轮廓。gradient_body60.png 已目视检查。Tabby Cat 段落改用透明底同角色素材：猫耳从发顶自然长出，单眼眨眼并带轻微坏笑；以粒子源采样，并在入段时渐变重排，不再叠加独立三角耳。颈部以下继续压暗并融入背景，实际 GPU 截图 `delivery_review/gpu_verified_tabby_v2.png` 已检查。
棋盘神之手改用 assets/divine_hand_v1.png：内置 image_gen 参考用户提供手型生成，提示词为修长自然五指、纯黑无图案、冰白青紫细轮廓光、从右上伸入、拇指食指捏住棋子冠部、透明背景。chess_scene.py 负责同步手指锚点与棋子运动，已生成 divine_hand_chess.png。
此前连续播放报告为 216 秒、平均 59.98 FPS；该结果也早于本轮修改。历史最大目标采样延迟 0.656 秒（含启动），需在整曲复核中重新测量。

故障段用户修订：125.7–162.8 秒取消抬手/抵唇，使用 assets/breakdown_reference_v1.png 的双臂垂下红黑反色特写。该素材由内置 image_gen 依据原角色及用户反色示例生成，提示词重点为黑色脸部暗面、猩红/浅红眼睛和发丝亮边、清晰五官、无抬手、无图案、透明背景。已接入实际 GPU 粒子目标，预览 execution150_redblack.png。
已导出的 world_execute_me_preview.mp4 是更早的整曲检查版（H.264/AAC，1280×854，30 FPS，212 秒），不是当前源码版本的成片。
新增 --control-test 已通过实际 Pygame 键盘事件路径：暂停、冻结时钟、暂停状态右/左跳转、R 重置、恢复、Q 退出。


## 已有成片与历史归档

- world_execute_me_final.mp4：最终整曲成片。
- world_execute_me_source.zip：29 个文件，含源代码、原始与新增角色素材、干净版 MP3、依赖、启动文件和说明。
- delivery_manifest.json：源包大小及 SHA-256。
- 以上视频与归档是早先版本；本轮只更新源文件和运行配置，未重新导出视频，也未创建新压缩包。
