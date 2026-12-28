# DentalGuard V7 合成图实验报告

## 数据与方法

本次实验纳入 46 张截图式合成照片，来自 29 只虚构犬。新增 9 张，3 张纳入训练，6 张组成新鲜留出测试集。训练 25 张/18 犬，验证 15 张/5 犬，测试 6 张/6 犬。旧测试集另存，未并入本报告。各组犬只编号无重叠。标签由助手逐图做外观初检，未知标签使用掩码。画质不可判读时屏蔽征象监督。

共享小型 CNN 输出画质可判读性和五项征象。AdamW 固定学习率 0.001，权重衰减 0.01，批大小 8，种子 42。训练集应用亮度与对比度增强。训练目标为按标签频数加权的掩码 BCE，正负类权重为 (Npos+Nneg)/(2*Nclass)。轮末训练、验证和测试均报告未加权 BCE，使用 0.5 阈值。按验证 BCE 最低选择第 27 轮，复跑到该轮并核对前 27 轮指标逐项相同。

## 结果

第 1、27、30 轮验证 BCE 分别为 0.7021、0.5017、0.8952。第 27 轮与第 30 轮测试 BCE 分别为 0.5735 和 0.9552。第 27 轮放行 5/5 张可判读图，也放行了 1/1 张差图。五项征象共检出 2/6 个阳性标签，并出现 5 次误报。第 30 轮拒绝所有 6 张图，画质门之后检出 0/6 个阳性标签。

best_val.test_metrics.csv 提供第 27 轮逐项 TP、FP、TN、FN、灵敏度、特异度、95% Wilson 区间及画质门后指标。test_metrics.csv 提供末轮对应数据。区间只描述这批合成图上的单项计数；样本量极小且未经兽医复核，不能推断真实临床表现。五项征象应逐项阅读，汇总标签数可以包含同一图的多个标签。

## 复现

从项目根目录执行。将最后一个命令所用 Python 配置为安装了 matplotlib 的环境。

```powershell
$env:OMP_NUM_THREADS = "2"
$env:MKL_NUM_THREADS = "2"
$p = "dentalguard/ml"
$s = "$p/study_v7"
python "$p/oral_screen.py" train --archive "$s/development.zip" --val-cases B D E F H --epochs 30 --augment --balance --out "$s/model.pt"
python "$p/oral_screen.py" test --archive "$s/holdout.zip" --checkpoint "$s/model.pt" --report "$s/test.json"
python "$p/oral_screen.py" train --archive "$s/development.zip" --val-cases B D E F H --epochs 27 --augment --balance --out "$s/best_val.pt"
python "$p/oral_screen.py" test --archive "$s/holdout.zip" --checkpoint "$s/best_val.pt" --report "$s/best_val.test.json"
python "$s/report.py"
```
