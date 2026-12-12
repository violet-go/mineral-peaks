## 山河初照｜制作记录

[回到首页](README.md) · [画面设定与改稿](DIRECTOR.md)

### 一条河，两个机位段

先选了《璃月的日出》开头的一段。前段的拨弦间隙很长，正好让视线沿水面走。桥先放在画外，等下一次起音，用一个切镜把远处的水接到眼前。

| 起镜试拍 | 保留下来的起镜 |
| --- | --- |
| ![起镜穿入岸边的山体，只剩贴近眼前的一片岩色。](docs/frames/inside-bank.jpg) | ![抬高并调整机位后，河道与水面的碎金可见。](docs/frames/f0.jpg) |

最初的低机位穿进了左岸。把起点移到水面上方约 13 米，河湾才露出来。两段摄影机轨迹都写在 [shot.hpp](src/shot.hpp) 中。下面这相邻的两帧，共用一个剪辑时刻，机位却不同。

| 第 310 帧 · 河道 | 第 311 帧 · 拱桥 |
| --- | --- |
| ![河道退到远处。](docs/frames/f310.jpg) | ![一声拨弦，视线落在桥拱和瀑布的交点。](docs/frames/f311.jpg) |

镜头参数在 `311/24` 秒处断开，不在两个机位之间插值。[optics.cpp](src/optics.cpp) 把每次曝光中心的机位交给 Blender。渲染器则沿同一条轨迹，在一次曝光内采样 16 个时刻和亚像素位置。快门角度为 172.8°，即每帧间隔的 48%。

### 把画面里的距离搭出来

[karst.py](src/karst.py) 先生成峰体与岩台，再向下探测实际岩面。老松的根要贴住山石，木栈道的柱脚也要各自找到落点。早期试画里，亭前有树根悬空，后来换个角度又看见几根立柱离地。现在，[timber.py](src/timber.py) 找不到对应岩面时会指出柱位并中止构建。

近松、桥亭和主瀑分处三层。[trees.py](src/trees.py) 控制松枝的伸展，[valley.py](src/valley.py) 则把两处撞岩后的飞溅与底部水沫分开生成。

[mesh.py](src/mesh.py) 把同一套几何保存为能打开的 Blender 场景和供渲染器读取的网格、实例数据。制作机为 Apple M5 Pro，64 GB 统一内存。这一版导出 31 组网格，计入实例后约 2644 万个三角形。这是本片的场景规模，不是硬件最低要求。

### 让颜料留在山上

[quilt.cpp](src/quilt.cpp) 从岩面、暗谷和松皮等区域取样，找出相邻纹理差异较小的接缝，拼成可平铺的色层和起伏层。[brush.hpp](src/brush.hpp) 生成从饱蘸到干擦的刀痕。[paint.metal](src/paint.metal) 在岩石的三维位置和树干的局部坐标上取样。改变视线时，刀痕仍附着在原处，反光则随之变化。

[render.mm](src/render.mm) 先绘制静态遮蔽与日光阴影，再为各次快门采样计算倒影、主画面、瀑布、水面和空气中的散射。先以 5640 × 2400 绘制，再用 Lanczos 缩到 3760 × 1600。

第 672 至 755 帧是从全片中选出的 84 帧。这一段最方便检查松针闪烁、岩肩遮挡和笔触滑动。

| 试片起点 | 试片终点 |
| --- | --- |
| ![第 672 帧](docs/frames/f672.jpg) | ![第 755 帧](docs/frames/f755.jpg) |

[observe.py](src/observe.py) 在岩面选点，把同一小块石头投影到后续画面，再分别比较跟随岩石和固定在屏幕原位的亮度纹样。相关系数越接近 1，首尾纹样越相似。可用下方的 `make observe` 复查。

这次无声试片中，21 处有清晰纹理、移动超过 8 像素的近景样本，首尾位移中位数约为 282 像素。跟随岩石的相关系数中位数为 0.983，留在屏幕原位为 −0.030。它只检查这些位置的岩面纹样。松针、瀑布和薄雾还要回到连续画面里看。

### 输出和署名

[film.py](src/film.py) 在切镜和试片边界处分段，每段至多 48 帧。中间片按 16 位 RGB、FFV1 无损编码。正式试片里的两段会被整片直接复用。影片用 10 位 HEVC 和 BT.709 色彩标记输出。社交版再由 [social.mm](titles/social.mm) 和 [plate.h](titles/plate.h) 绘制题字、朱印和片尾，单独编码为 H.264。净画面的素材里没有文字。

### 在 Mac 上试一张画

想看三维场景，先运行 `make scene`，再用 Blender 打开新生成的 `build/valley.blend`。默认取景是第 754 帧的全景。拖动时间轴看松枝、桥和瀑布的遮挡关系，小键盘 0 可以切换摄影机视角。

Blender 文件保留几何和运镜。矿彩、水流、雾和最终的光色由独立的 Metal 渲染器绘制，按 F12 得不到这些效果。要生成影片，需要 Apple Silicon Mac、完整 Xcode 与 Metal 编译工具、Blender、FFmpeg（含 ffprobe）、make 和 uv。制作环境为 Blender 5.2.0 LTS、Apple Metal 32023.921、FFmpeg 8.1.2。

在仓库根目录执行：

```sh
make scene
```

即可通过 Blender 生成三维场景（`build/valley.blend` 与 `build/valley.bin`）。如需跑通完整矿彩渲染与出图，需另行指定颜料纹理采样底图（`PIGMENT_SRC=/路径/你的颜料底图.png`）：

```sh
make preview PIGMENT_SRC=/绝对路径/你的颜料底图.png
open work/preview.png
```

这会生成第 754 帧的小样。想换个角度看，试试切到桥下的第一帧：

```sh
uv run --no-project src/film.py still --preview --frame 311 --out work/bridge.png
```

默认读取 `/Applications/Blender.app/Contents/MacOS/Blender`。其他安装位置可在命令后指定 `BLENDER="/实际路径/Blender"`。无须调用图像生成服务或配置 API 密钥。

### 从静帧到整片

按需运行下一项。每一步都有单独的画面可看，全片会复用同一组渲染设置下已完成的试片帧段。

| 命令 | 产物与观察位置 |
| --- | --- |
| `make scene` | `build/valley.blend` 与 `build/valley.bin`。在 Blender 时间轴找 Current、Arch、Flute、Ascent、Panorama 五个标记。 |
| `make hero` | `work/first-light-f0754-3760x1600.png`。放大看右下方石青和石绿交接的刀口。 |
| `make proof` | `work/first-light-f0672-0755.mp4`。3.5 秒，观察岩肩怎样遮住栈道。 |
| `make observe` | 读取上一步的试片，在终端并排显示跟随岩面和固定屏幕位置的纹理相关性。 |
| `make film` | `work/first-light-3760x1600-24p.mp4`。完整净画面，903 帧、24 fps、37.625 秒。 |
| `make social` | 读取上一步的完整影片，叠加行楷片名和片尾署名，输出 `work/first-light-social-3760x1600-24p.mp4`。 |

全片建议为中间文件预留 60 GiB。FFmpeg 需要 FFV1、libx265，社交版另用 libx264。中断后重跑同一命令即可。更换几何、颜料、渲染程序或着色器后会生成新的缓存目录。

默认输出无声影片。使用自己的音乐时，音频从全片第 0 秒起算，需覆盖输出片段的结束时间，试片也沿用同一时间轴。

```sh
make film SCORE="/绝对路径/你的配乐.m4a"
make social
```

片头片尾沿用原作署名，字形来自本机的行楷、宋体、Baskerville 和 MiSans。若替换配乐或创作自己的版本，请同步修改 [titles/social.mm](titles/social.mm) 中的署名和 [titles/encode.sh](titles/encode.sh) 中的影片信息。缺少字体时请先安装对应字款或替换字体名，仓库不分发字体文件。

### 说明

本仓库为当前阶段的源码与文档快照：程序化建模脚本、Metal 着色器与渲染源码均已完整保留，供同行查阅实现细节与参考复现思路；配乐音频与私有纹理素材不随公开仓库分发。当前尚未选定开源许可证。
