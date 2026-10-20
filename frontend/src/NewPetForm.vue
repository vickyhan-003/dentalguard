<script setup lang="ts">
defineProps<{model:any,saving:boolean}>();
defineEmits<{save:[startScreening:boolean],cancel:[]}>();
</script>

<template>
  <section class="panel new-pet-page" aria-labelledby="new-pet-title">
    <button type="button" class="back-to-pets" :disabled="saving" @click="$emit('cancel')">← 返回我的宠物</button>
    <div class="new-pet-heading"><span class="section-intro">健康档案</span><h1 id="new-pet-title">新建宠物档案</h1><p>先填写名字，其余信息可按实际情况补充。每只宠物的筛查和复查记录独立保存。</p></div>
    <el-form label-position="top" class="new-pet-form" @submit.prevent="$emit('save',false)">
      <el-form-item label="犬只名字" required><el-input v-model="model.name" maxlength="100" placeholder="例如：安安" autocomplete="off"/></el-form-item>
      <el-form-item label="品种"><el-input v-model="model.breed" placeholder="可选填"/></el-form-item>
      <el-form-item label="出生日期"><el-date-picker v-model="model.birth_date" value-format="YYYY-MM-DD" placeholder="选择出生日期"/></el-form-item>
      <el-form-item label="体重（kg）"><el-input-number v-model="model.weight_kg" :min=".1" :precision="1"/></el-form-item>
      <el-form-item label="既往牙科史"><el-input v-model="model.dental_history" type="textarea" :rows="3" placeholder="例如：曾洗牙、拔牙或接受牙周治疗"/></el-form-item>
      <el-form-item label="慢性病与医疗备注"><el-input v-model="model.medical_notes" type="textarea" :rows="3" placeholder="例如：慢性病、用药及过敏情况"/></el-form-item>
      <div class="new-pet-consent"><el-checkbox v-model="model.research_consent">自愿授权去标识照片用于项目研究</el-checkbox><small>默认不授权，不影响档案管理和口腔筛查。</small></div>
      <div class="new-pet-actions"><el-button type="primary" size="large" :loading="saving" :disabled="!model.name.trim()" native-type="submit">保存档案</el-button><el-button size="large" :loading="saving" :disabled="!model.name.trim()" @click="$emit('save',true)">保存并开始筛查</el-button></div>
    </el-form>
  </section>
</template>

<style scoped>
.new-pet-page{max-width:900px;background:var(--paper)}
.back-to-pets{border:0;background:transparent;color:var(--field);padding:8px 0;min-height:44px;cursor:pointer}
.new-pet-heading{margin:20px 0 28px}.new-pet-heading h1{max-width:none;font-size:clamp(25px,3vw,32px);line-height:1.4;margin:8px 0 12px;letter-spacing:0}.new-pet-heading p{max-width:52ch;margin:0;color:var(--muted);line-height:1.8}
.new-pet-form{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:0 24px}.new-pet-form>*{min-width:0}.new-pet-form :deep(.el-date-editor.el-input),.new-pet-form :deep(.el-input-number){width:100%}.new-pet-form :deep(.el-input__wrapper){min-height:44px}.new-pet-consent,.new-pet-actions{grid-column:1/-1}.new-pet-consent{padding:16px 0 24px}.new-pet-consent :deep(.el-checkbox){height:auto;min-height:44px;align-items:flex-start;padding-top:10px;white-space:normal}.new-pet-consent :deep(.el-checkbox__label){line-height:1.5;white-space:normal}.new-pet-consent small{display:block;color:var(--muted);line-height:1.7;margin-left:24px}.new-pet-actions{display:flex;gap:12px;flex-wrap:wrap;border-top:1px solid var(--surface);padding-top:24px}.new-pet-actions :deep(.el-button){margin:0;min-height:48px;font-size:16px}
@media(max-width:620px){.new-pet-form{grid-template-columns:1fr}.new-pet-actions{flex-direction:column}.new-pet-actions :deep(.el-button){width:100%}.new-pet-heading{margin-top:16px}}
</style>
