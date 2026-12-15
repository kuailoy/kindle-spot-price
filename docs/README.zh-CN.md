# kindle-spot-price 中文说明

在越狱的 Kindle Paperwhite 3 锁屏上显示芬兰当天的现货电价，原生阅读器照常使用。

## 图上有什么

<p align="center"><img src="preview-morning.png" width="600" alt="锁屏预览（示例数据）"></p>

图片是横版的（Kindle 横放，顶边在左手边），文字是英文：

- **左边：现在**
  - 当前小时的电价（大字），下面是状态标签：CHEAP（< 8）、MODERATE（< 20）、EXPENSIVE（< 30）、VERY EXPENSIVE
  - 当天最贵和最便宜的 2 小时区间及均价
  - 最佳洗衣时段：今天剩余时间里、7 点到 22 点之间最便宜的连续 2 个整点小时，比如 `20 – 22`；晚上已经没有合适时段时，改为显示明天的
- **右边：今天**：24 小时电价柱状图，每小时取 4 个 15 分钟价格的平均值，单位 c/kWh，含增值税
  - 柱子的灰度表示绝对价格，每 4c 一级，从浅灰（< 4）到黑色（≥ 40）
  - 纵轴平时是 0 到 20；当天最高价超过 20 时，扩大到下一个 5 的倍数
  - **LOW / HIGH** 背景带标出最便宜和最贵的 2 小时
  - 虚线和 **NOW** 标记当前小时的起点

### 视觉设计思路

- **一眼回答两个问题**：左边回答"现在该不该用电"（大数字 + 状态标签），右边回答"今天什么时候用"（柱状图），其他都删掉了
- **为 16 级灰度的墨水屏设计**：所有灰色都是 17 的倍数，不会被抖动成杂点；柱子不描边，最浅的柱子用浅灰而不是白色，便宜的小时在白底上也看得见
- **灰度表示绝对价格，高度表示当天走势**：每 4c 一级灰，便宜的日子即使柱子很高，颜色也是浅的
- **稳定的纵轴**：平时固定 0 到 20，只有高价日才扩大（参考了 Helen App），每天的图看起来一致，图变高本身就说明"今天贵"
- **用高亮代替标注**：最便宜和最贵的 2 小时用背景带表示，LOW 永远最浅，HIGH 比带内柱子浅几级，背景带不会盖住柱子；当前小时用一条虚线标在它的起点
- **去掉没有帮助的元素**：图例、参考线、均线、柱子边框、分隔线、指示三角，都试过，最后因为去掉后更清楚而删掉
- **字体**：Inter 和 Inter Display，只用三种字号（大数字、数值、小标签）；时间统一写成 `17 – 19`；横轴每 3 小时一个刻度，落在整点分界线上；图标对齐数字的中线
- **横版**：24 根柱子更舒展。图片按 1448 × 1072 绘制，再旋转成 Kindle 锁屏要求的竖向 1072 × 1448

价格是 Nord Pool 芬兰区现货价，含税，不含电力公司的加价和电网传输费。

## 原理和刷新策略

电价提前一天就确定了，所以尽量让 Kindle 不用联网：

1. **云端提前生成**：每天 16:30（芬兰时间）由外部定时器启动 GitHub Actions（这一次不做检查，直接生成），为今天和明天的每个小时各画一张图，发布到 GitHub Pages。17:30、19:00、21:00 和第二天 06:30 再各检查一次：线上的 `frames/manifest.txt` 里图已经齐了就直接跳过，缺图才重新生成。不使用 GitHub 自带的定时任务，因为它经常推迟十几个小时甚至不跑
2. **Kindle 每天下载一次**：晚上 18 点后连着 Wi-Fi 时，下载明天的图，删掉前一天的
3. **整点离线换图**：每到整点，把对应的图复制到锁屏，不需要联网
4. **锁屏期间定时唤醒**：硬件闹钟每个整点把休眠中的 Kindle 叫醒（默认 7 点到 22 点，23 点到 7 点不打扰），1 秒左右刷新锁屏，然后自己睡回去。不开 Wi-Fi，也不会进入主界面

锁屏图的替换方式：把内部存储里的一个文件夹"挂载"到系统锁屏图文件夹上，系统分区不做任何修改，重启后自动恢复原样。

已知限制：每次定时唤醒后，系统会先等大约 95 秒才真正进入深度休眠（和按电源键锁屏后的等待一样），一天大约多耗 1% 电量，目前可以接受。详细的测试过程和数据见 [update-strategy.md](update-strategy.md)（英文）。

## 安装

### 第一步：发布图片

1. 把这个仓库推送到 GitHub
2. 仓库 **Settings → Pages**，**Source** 选 **GitHub Actions**
3. **Actions → Update price image → Run workflow**，手动运行一次
4. 约一分钟后，网址是 `https://<你的用户名>.github.io/kindle-spot-price/`（最近一次生成的图 `kindle.png`，每小时的图在 `frames/` 里）
5. 配置每天启动 workflow 的外部定时器（workflow 里没有 GitHub 定时任务）。Linux VM 上的做法见 [deploy/vm/README.md](../deploy/vm/README.md)（英文），其他平台见 [update-strategy.md → The external timer](update-strategy.md#the-external-timer)

### 第二步：Kindle

前提：Kindle Paperwhite 3 已越狱（在固件 5.16.2.1.1、WinterBreak2 越狱上测试过）。

项目里的相关文件：

```
kindle/
├── scriptlets/
│   ├── ss_on.sh      Lockscreen ON / Refresh（开启 / 刷新）→ 拷进 Kindle 的 documents 文件夹
│   └── ss_off.sh     Lockscreen OFF（关闭） → 拷进 Kindle 的 documents 文件夹
├── sslive/
│   ├── url.txt       你的 GitHub Pages 网址 → 拷进 Kindle 的 sslive 文件夹
│   └── config.txt    整点唤醒和免打扰时段设置 → 拷进 Kindle 的 sslive 文件夹
└── tools/
    ├── ss_diag.sh    可选的只读检查脚本，正常使用不需要
    ├── wake_diag.sh  可选：电源事件和硬件时钟检查（只读）
    └── wake_test.sh  可选：一次性的定时唤醒测试
```

> **只拷文件，不要拷文件夹。** 如果把一个叫 `documents` 的文件夹拖到 Kindle 上，Finder 会提示"替换"已有的 `documents` 文件夹，点了就会把你的书全部删掉。

#### 安装步骤

1. **填写网址**：打开项目里的 `kindle/sslive/url.txt`，把 `YOUR-USER` 换成你的 GitHub 用户名。以 `#` 开头的行是说明，会被忽略。改完先在浏览器里打开"你的网址 + `frames/manifest.txt`"，能看到一列文件名就说明网址对了。
2. **连接 Kindle**：USB 连上 Mac，Finder 里会出现 `Kindle`（路径是 `/Volumes/Kindle`）。
3. **拷贝两个脚本**：在 Finder 里同时选中 `ss_on.sh` 和 `ss_off.sh`，拖**进** Kindle 的 `documents` 文件夹里面。如果提示有同名文件，选"替换"，这只会替换这两个文件。
4. **拷贝 `url.txt` 和 `config.txt`**：拖进 Kindle 根目录的 `sslive` 文件夹。如果还没有 `sslive`，先在 Kindle 根目录新建一个。`config.txt` 用来设置整点唤醒和免打扰时段，不放的话就用默认值（开启，23 点到 7 点免打扰）。

   第 3、4 步也可以在终端里完成（先 `cd` 到项目文件夹）。`-X` 表示不拷贝 macOS 的附加信息，否则 Kindle 上会多出 `._ss_on.sh` 这样的隐藏文件，可能在书库里显示成打不开的"书"：

   ```bash
   cp -X kindle/scriptlets/ss_on.sh kindle/scriptlets/ss_off.sh /Volumes/Kindle/documents/
   mkdir -p /Volumes/Kindle/sslive
   cp -X kindle/sslive/url.txt kindle/sslive/config.txt /Volumes/Kindle/sslive/
   dot_clean -m /Volumes/Kindle      # 清理之前用 Finder 拷贝时留下的 ._ 文件
   ```
5. **弹出 Kindle**：在 Finder 里点"推出"，再拔线。
6. **锁屏设置**：在 Kindle 设置里关闭 **显示封面**（Display Cover），让锁屏使用系统自带的图片。
7. **启动**：确认 Wi-Fi 已连接，在书库里点 **Lockscreen ON / Refresh**。如果之前运行过旧版本，先点一次 **Lockscreen OFF**。屏幕上会显示类似 `Lockscreen ON. Showing: 20261121-13.png` 的信息。

#### 检查是否生效

| 检查方法 | 正常的结果 |
|---|---|
| 按电源键锁屏 | 显示电价图，右上角是当前小时 |
| 连 USB 打开 `sslive/log.txt` | 有 `download: 24 new, 0 failed` 和 `showing 年月日-小时.png` |
| 醒着跨过一个整点后锁屏 | 右上角变成新的小时 |
| 整点前锁屏，过了整点解锁，再锁屏 | 右上角变成新的小时 |
| 18 点后连着 Wi-Fi 用一下 Kindle | 日志里又多一行 `download: 24 new`（明天的图） |

如果屏幕上显示 `Using current.png ...` 或 `ERROR: no image yet`，说明没下载到图：检查 Wi-Fi 和 `url.txt`，再看 `sslive/log.txt` 里的错误信息。

#### 日常使用

- 不需要任何操作：Kindle 醒着时会自动下载和换图
- **重启后**会恢复成原来的锁屏，点一次 **Lockscreen ON / Refresh** 即可
- **Lockscreen OFF**：恢复原来的锁屏，停止后台脚本，并取消整点唤醒闹钟
- **更新脚本到新版本**：重复安装步骤 3、5、7
- 再点一次 **Lockscreen ON / Refresh** 会重新下载所有图片（比如图片设计改了之后）
- **卸载**：点 **Lockscreen OFF**，删掉 `ss_on.sh`、`ss_off.sh` 和 `sslive` 文件夹。内部存储的 `/var/local/sslive` 里会留下约 1.5 MB 已下载的图，不影响使用，想删可以通过 SSH 或 kTerm

#### 可选：检查脚本

`kindle/tools/ss_diag.sh`（在书库里显示为 **Screensaver Check**）只读取信息，不改任何东西：系统锁屏图片、可用的工具、屏幕分辨率等。拷进 `documents` 运行后，连 USB 查看 `ss_diag/info.txt`。出问题需要排查，或者想在其他型号的 Kindle 上用时才需要，平时不用装。

## 目前的限制

- 锁屏期间的整点唤醒不开 Wi-Fi，只用本地已有的图换图，不下载。新图要等下次解锁、连着 Wi-Fi 时才会下载：如果头天晚上没解锁过，第二天早上锁屏会停在前一天最后一张图，直到解锁一次
- 每次整点唤醒后，系统要等约 95 秒才重新休眠，一天大约多耗 1% 电量。从日志看，每天总共掉电约 3%
- Kindle 重启后不会自动恢复，需要在书库里再点一次 **Lockscreen ON**

## 注意

- workflow 里没有 GitHub 定时任务，没配外部定时器的话，只会在 push 或手动点 **Run workflow** 时运行。外部定时器的配置见 [deploy/vm/README.md](../deploy/vm/README.md)。
- 越狱有风险，后果自负。本项目的锁屏方法不写入系统分区，但不做任何保证。
