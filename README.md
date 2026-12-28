# DentalGuard 银龄犬口腔健康中心

网站集成口腔辅助筛查、护理与导诊、可交互硬件展示，以及模型训练参数与实验结果。模型分数用于演示，临床判断由兽医完成。

## 运行网站

安装 Docker 和 Compose。在仓库根目录将 .env.example 复制为 .env，然后运行：

```sh
docker compose up -d --build
```

- [项目首页](http://localhost:18080/)
- [拍摄硬件交互演示](http://localhost:18080/model-demo/hardware.html)
- [模型参数与实验结果](http://localhost:18080/model-demo/models.html)
- [合成示例推理](http://localhost:18080/model-demo/)

首次构建需联网获取 Docker 镜像及依赖。此仓库收录可运行的前后端源码，通过 Docker 启动推理服务。GitHub 仓库页面用于浏览项目和获取交付文件。

## 当前模型与训练成果

| 项目 | 当前部署 |
| --- | --- |
| 模型 | 三层 CNN，输出画质与五项可见征象 |
| 数据 | AI 合成图按犬只分组，训练 25、验证 15、测试 6 张 |
| 参数 | 随机初始化，AdamW，学习率 0.001，权重衰减 0.01，批大小 8，种子 42，第 27 轮权重 |
| 损失 | 带掩码的类别加权二元交叉熵 |
| 留出表现 | BCE 0.5735，画质门后检出 2/6 个阳性征象标签，5 次征象误报，唯一不可判读图被放行 |

有效标签的训练损失为加权 BCE 之和除以有效标签数。某标签的类权重为 w(c) = (N正 + N负) / (2 × N类)。未知征象标签被屏蔽，画质不合格时仅监督画质项。报告中的验证和测试 BCE 使用未加权计算。

![训练与验证损失曲线](ml/demo_app/board/loss.png)

- [训练与验证数据](ml/study_v7/development.zip) · [独立留出数据](ml/study_v7/holdout.zip) · [数据与评估协议](ml/DATA_PROTOCOL.md)
- [权重](ml/demo_app/model.pt) · [训练代码](ml/oral_screen.py) · [复现命令](ml/demo_app/README.md) · [权重和数据校验值](ml/SHA256SUMS)
- [逐轮训练记录](ml/demo_app/model.metrics.json) · [逐图测试结果](ml/demo_app/evaluation.json) · [逐项指标与置信区间](ml/study_v7/best_val.test_metrics.csv)
- [半监督试验](ml/pawpaw_pilot/) · [合成补图微调对照](ml/synthetic_followup/REPORT.md) · [PawPawHealth 导出审计](ml/PawPawHealth_v2_audit.json) · [公开真实照片观察记录](ml/commons_check/REPORT.md)
- [R04.6 硬件图纸](ml/demo_app/board/hardware.pdf) · [原交付版说明](docs/原交付版说明.md)

第二个圈划模型保留展示入口，等待权重与接口资料。发布的数据包是 AI 合成训练资料。原始第三方图像和真实队列资料按各自来源与权限管理。
