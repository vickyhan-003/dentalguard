# Wikimedia Commons 真实犬照片推理

照片按来源原样保存。本次使用 V7 和 PawPawHealth 弱监督权重，统一以 0.5 作比较阈值。推理分数见 scores.csv。公开页描述用于单张核对。其他标签保持未知，尚无兽医复核参考标签。各照片是否与 PawPawHealth 的原图来源重合尚未确认。

| 本地照片 | 作者 | 许可 | 出处 |
| --- | --- | --- | --- |
| periodontal.jpg | Corak80 | [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/) | [文件页](https://commons.wikimedia.org/wiki/File:Canine_periodontal_disease_-_dental_calculus_and_gingivitis.jpg) |
| calculus.jpg | Uwe Gille | [CC BY-SA 3.0](https://creativecommons.org/licenses/by-sa/3.0/) | [文件页](https://commons.wikimedia.org/wiki/File:Zahnstein-Hund.jpg) |
| gingivitis.jpg | MarialeegRVT | [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/) | [文件页](https://commons.wikimedia.org/wiki/File:Canine_Gingivitis.jpg) |
| labrador.jpg | OakleyOriginals | [CC BY 2.0](https://creativecommons.org/licenses/by/2.0/) | [文件页](https://commons.wikimedia.org/wiki/File:Labrador_teeth.jpg) |

Bottom teeth.JPG 下载收到 HTTP 429，未参与推理。两模型均放行 4 张照片。V7 在公开描述明确有龈炎的两张图上龈缘发红分数低于 0.5。弱监督模型将四张全部判为龈缘发红，同时把明确描述有牙石的 calculus.jpg 排在阈值以下。由于缺少复核阴性及画质失败样本，本次仅报告逐图分数。
