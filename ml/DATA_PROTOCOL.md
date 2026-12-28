# 犬口腔照片数据接入与评估

## 数据来源与用途

- PawPawHealth 的公开项目页列出 804 张图、gingi/sarro 两个分割类别及 CC BY 4.0。项目页没有给出犬只分组、采集来源或兽医复核说明。优先取得带版本的原始导出，检查原图、增广图及重复图、动物种属、病例分组和标注覆盖。通过后可用于沉积及龈缘标签的训练试验。https://universe.roboflow.com/pawhealthasistente-canino/pawpawhealth-vw9ly
- dog dental 项目页列出 63 图、tartar 系列及 teeth 框，页面标注 CC BY 4.0。dog_dental_ai 项目页列出 203 图及 tartar 掩膜，展示的模型版本另标 549 图。使用时记录实际版本、导出文件和原始图数。两者均需复核来源并与 PawPawHealth 交叉去重。https://universe.roboflow.com/final-year-project-6yujd/dog-dental-lp1ah 和 https://universe.roboflow.com/aitest-sdyw5/dog_dental_ai
- 本地 108 犬 Excel 只有犬只、评审及参考分期等字段，工作簿无嵌入图片。参考分期中 89 条为数值分期，19 条为其他结局或缺牙片等。三个队列 ZIP 都是 CSV。当前本地文件无法与口腔照片配对做图像监督。访问更多资料按 Morris 数据申请说明处理。https://datacommons.morrisanimalfoundation.org/data-access

## 导入与参考标准

当前训练包用 photos/{case_id}/{image_file} 和 annotations.csv。case_id 作为稳定且跨数据源可区分的犬只编号。每犬一个同次就诊的视角集合，现有加载器要求每犬每视角至多一图。需要多次就诊时应先扩展加载器支持就诊键，并始终按犬只分组。另保留来源、版本、授权、就诊键、诊所、设备、复核者和争议裁定记录。

分割框或掩膜经复核后可转成对应的逐图可见阳性。只有确认标注覆盖了该可见区域且该征象未出现，才填 0。漏标、未覆盖、无法判读统一标 uncertain。仅在能判读目标区域时填 usable=1。需要取得真实犬只分组才能将候选图纳入可追溯的实验。多名兽医独立复核，记录分歧及裁定。临床牙周分期单独记录同次就诊的牙周探诊及牙片，采用 AAHA / WSAVA 参照。VOHC 评分适合参考牙菌斑和牙石记录方法。
- https://www.aaha.org/resources/2019-aaha-dental-care-guidelines-for-dogs-and-cats/essential-steps/
- https://onlinelibrary.wiley.com/doi/full/10.1111/jsap.13132
- https://vohc.org/trial-protocol-requirements/

## 实验与报告

参照 CLAIM 2024 的数据来源、参考标准、个体级分组和外部测试条目。当前训练命令和测试命令会检查跨切分的字节级重复图片，新检查点记录开发集图像指纹，测试仍拒绝重叠犬号。重编码或裁剪的近重复需另行审计。逐项报告阳性犬数、已知标签犬数、灵敏度、特异度、精确率、AP 和画质门后的漏检。AP 为按分数排序、按同分阈值累计的 Average Precision，正类或负类缺失时为空。当前指标为图像级，犬数为覆盖报告，多图真实测试需使用犬只聚类区间。
https://pmc.ncbi.nlm.nih.gov/articles/PMC11304031/

下一轮优先比较真实沉积与发红数据的加入效果。固定真实验证和外部测试，比较合成基线、真实数据微调及合成预训练后真实微调。画质单独报告差图拒绝和清晰阳性误拒。阈值仅由验证数据选择，外部真实测试冻结。当前 claim_eval.test.json 为 V7 合成试验的流程检查。

## 真实数据接入操作

PawPawHealth v2 的 COCO 分割导出用于人工复核候选图片。Roboflow 官方 API 导出要求认证，当前环境没有配置凭据；也可使用网页账号下载 ZIP。保留原始导出及其版本说明。
https://universe.roboflow.com/pawhealthasistente-canino/pawpawhealth-vw9ly/dataset/2
https://docs.roboflow.com/reference/fr/platform/rest-api/platform-api-openapi

以 review_manifest.csv 为模板，将已复核的照片写入清单。file 为相对清单目录的路径；case_id 是跨就诊保持一致的匿名犬号。保留 visit_id、图像来源、授权及复核人。每个犬号仅属于 train、validation、test 中的一个。重复导出、裁剪或未知犬号的候选图应先排查；当前脚本检出字节一致的重复文件。输出目录应是新目录。打包后，使用 split.json 的验证犬只列表统一运行真实数据从头训练和合成初始化微调。

```powershell
$p = "dentalguard/ml"
$r = "database/reviewed_experiment"
python "$p/pack_reviewed.py" "database/reviewed/manifest.csv" $r
$cases = @((Get-Content "$r/split.json" -Raw | ConvertFrom-Json).validation_cases)
python "$p/oral_screen.py" train --archive "$r/development.zip" --val-cases @cases --epochs 20 --augment --balance --out "$r/real_scratch.pt"
python "$p/oral_screen.py" train --archive "$r/development.zip" --val-cases @cases --epochs 20 --augment --balance --init-checkpoint "$p/study_v7/claim_eval.pt" --out "$r/real_transfer.pt"
python "$p/oral_screen.py" test --archive "$r/holdout.zip" --checkpoint "$p/study_v7/claim_eval.pt" --report "$r/synthetic_baseline.test.json"
python "$p/oral_screen.py" test --archive "$r/holdout.zip" --checkpoint "$r/real_scratch.pt" --report "$r/real_scratch.test.json"
python "$p/oral_screen.py" test --archive "$r/holdout.zip" --checkpoint "$r/real_transfer.pt" --report "$r/real_transfer.test.json"
```

先在验证集确定模型与阈值，再冻结配置进行真实外部测试。画质标签以可判读为正类，因此画质特异度为差图拒绝率，而 FN 为清晰图被误拒数；gated_signs.positives_blocked_by_quality 记录被画质门阻断的已知阳性征象。微调检查点继承初始化模型的开发数据指纹和犬号，测试会继续检查两阶段的数据重叠。

## PawPawHealth 弱监督与半监督试验

pawpaw_experiment.py 从 2,246 张导出图中按文件名前缀选出 366 个代表样本。该分组只用于减少增强副本，不代表犬只身份。213 张带 sarro 掩膜，178 张带 gingi 掩膜，140 张两项都没有标注。两种微调都保留 V7 的合成训练监督，公开掩膜只提供逐图阳性，缺失标注保留为未知。半监督组在未知标签上增加一致性损失，训练模型在原图分数不低于 0.8 或不高于 0.2 时监督亮度对比度变换后的分数。两组均从 V7 初始化，训练 3 轮，学习率 0.0002。

V7 的 6 张合成留出图用于回归检查，阈值 0.5。基线、弱监督、半监督的 BCE 分别为 0.5735、0.5063、0.5065。两种微调均检出 1/1 龈缘发红阳性且误报 1 次，沉积检出 2/2 且误报 2 次。半监督三轮分别使用 59、193、233 个软目标，全部来自高分方向，存在放大阳性偏差的风险。缺少经复核的真实阴性与独立真实测试集，结果只用于方法比较。实验输出见 pawpaw_pilot。
