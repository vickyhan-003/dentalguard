# DentalGuard 合成数据演示

在项目根目录运行以下命令。使用装有 torch、numpy 和 Pillow 的 Python 环境。

```powershell
python -m pip install -r dentalguard/ml/requirements.txt
python dentalguard/ml/demo_app/serve.py
```

打开 http://127.0.0.1:8765 。可以加载内置示例或上传合成图片，再点击分析。支持一至三张图。服务只监听本机，图片在内存中处理。

权重从随机初始化开始，使用 study_v7/development.zip 的 25 张 AI 合成训练图和 15 张 AI 合成验证图。B、D、E、F、H 作为验证犬只，study_v7/holdout.zip 的 6 张合成图片用于测试。采用 AdamW、学习率 0.001、带掩码的类别加权 BCE、训练时亮度及对比度增强，训练 27 轮。训练报告为 model.metrics.json，留出报告为 evaluation.json。示例中的 A 组三视角来自训练集，仅用于展示界面流程。

```powershell
$p = "dentalguard/ml"
$d = "$p/demo_app"
$s = "$p/study_v7"
python "$p/oral_screen.py" train --archive "$s/development.zip" --val-cases B D E F H --epochs 27 --augment --balance --out "$d/model.pt"
python "$p/oral_screen.py" test --archive "$s/holdout.zip" --checkpoint "$d/model.pt" --report "$d/evaluation.json"
```

当前演示阈值为 0.5。留出集中的不可判读图曾通过画质门，界面保留该示例以展示这一已知问题。模型分数只用于实验展示。

## 汇报展示

页面导航新增牙齿与口腔圈划、拍摄硬件。先加载合成示例，然后在圈划栏选视角并导入同尺寸的透明 PNG 掩膜。页面在本地叠加圈划，支持调整透明度。硬件栏可选择实拍照片或操作视频，媒体只在当前页面会话内预览，刷新后需要重新选择。

模型整合优先做两阶段对照。第一阶段用圈划模型生成牙齿及口腔的掩膜或区域框。第二阶段用同一数据切分比较整图基线和区域输入。训练和推理采用同一套区域生成与预处理。评价画质门还应保留原图以判断遮挡和拍摄距离。接入自动圈划需要已有模型的权重或推理 API、输入尺寸、类别映射，以及一组输入与输出示例。
