# 架构

Vue 单页应用调用 FastAPI。SQLite 保存档案、问卷、图像元数据、观察与规则证据；本地文件系统保存演示图片。`VisionProvider` 分为确定性 Mock 与 OpenAI-compatible 实现。图片先经 EXIF 校正、分辨率、模糊、亮度和过曝检查，再进入可见异常提取。`risk_engine` 独立计算红/橙/黄/绿/灰等级，红旗问卷拥有最高优先级。

