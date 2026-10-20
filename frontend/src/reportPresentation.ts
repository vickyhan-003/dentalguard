export function reportPresentation(report:any) {
  const demo = !!report.is_demo;
  const state = report.image_analysis_state;
  const real = !demo && state === 'complete' && report.analysis_provider && report.analysis_provider !== 'mock';
  const heading = demo ? '合成案例演示' : state === 'demo' ? '未启用真实图片识别' : state === 'unavailable' ? '本次图片识别未完成' : !real ? '照片资料尚不完整' : '已返回图片观察';
  const detail = demo ? '用于了解使用流程，不是实际病例，不写入你的宠物档案。' : real ? '图片只能记录可见表面；主人描述与图片观察分别列出，不代表诊断。' : '不能据此说照片没有异常。已报告的症状仍独立用于就医分流，不必等待重拍或服务恢复。';
  const initial = demo ? '示例行动建议，不是你的宠物的筛查结论' : !real && report.risk_level === 'green' ? '信息不足，不能给出未发现异常的结论' : report.initial_screening;
  return {demo, real, heading, detail, initial, findingSource:demo ? '合成示例数据' : real ? '照片可见观察' : '未验证的观察条目（不作为真实图片结论）'};
}
