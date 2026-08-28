<template>
	<el-dialog v-model="visible" title="重训评估" width="600px" :close-on-click-modal="false" @close="resetForm">
		<el-alert
			title="按搜索出的架构从头训练, 以测试集精度评估架构真实质量(耗时通常远大于搜索阶段)"
			type="info"
			:closable="false"
			show-icon
			style="margin-bottom: 16px"
		/>
		<el-form ref="formRef" :model="form" :rules="rules" label-width="120px">
			<template v-if="schema && Object.keys(schema).length">
				<el-form-item v-for="(s, key) in schema" :key="key" :label="s.label || key" :prop="'params.' + key">
					<el-input-number
						v-if="s.type === 'number'"
						v-model="form.params[key]"
						:min="s.min"
						:max="s.max"
						:step="s.step || 1"
						style="width: 100%"
					/>
					<el-switch v-else-if="s.type === 'boolean'" v-model="form.params[key]" />
					<el-select v-else-if="s.type === 'select'" v-model="form.params[key]" style="width: 100%">
						<el-option v-for="opt in s.options" :key="opt" :label="opt" :value="opt" />
					</el-select>
					<el-input v-else v-model="form.params[key]" />
				</el-form-item>
			</template>
			<el-empty v-else description="该算法未配置重训参数" :image-size="60" />
		</el-form>
		<template #footer>
			<el-button @click="visible = false">取消</el-button>
			<el-button type="primary" :loading="submitting" :disabled="!Object.keys(schema || {}).length" @click="submit">
				提交重训
			</el-button>
		</template>
	</el-dialog>
</template>

<script lang="ts" setup>
import { ref, reactive, computed } from 'vue';
import { ElMessage } from 'element-plus';
import { GetAll as GetAlgorithms } from '../algorithm/api';
import { RetrainTask } from './api';

const emit = defineEmits(['success']);

const visible = ref(false);
const submitting = ref(false);
const formRef = ref();
const taskId = ref<number | null>(null);
const schema = ref<Record<string, any>>({});

const form = reactive<any>({
	params: {} as Record<string, any>,
});

// 数值范围校验: 依据重训参数定义动态生成, 与创建任务表单一致
const rules = computed(() => {
	const base: any = {};
	for (const key of Object.keys(schema.value || {})) {
		const s = schema.value[key];
		if (s?.type !== 'number') continue;
		base[`params.${key}`] = [
			{
				validator: (_rule: any, value: any, callback: any) => {
					// 允许留空, 提交时由后端用默认值补全
					if (value === undefined || value === null || value === '') return callback();
					const num = Number(value);
					if (Number.isNaN(num)) return callback(new Error(`${s.label || key}必须是数值`));
					if (s.min !== undefined && num < s.min) return callback(new Error(`${s.label || key}不能小于${s.min}`));
					if (s.max !== undefined && num > s.max) return callback(new Error(`${s.label || key}不能大于${s.max}`));
					callback();
				},
				trigger: 'blur',
			},
		];
	}
	return base;
});

const resetForm = () => {
	taskId.value = null;
	schema.value = {};
	form.params = {};
};

// 打开对话框: 拉取算法的重训参数定义, 优先回填上次重训使用的参数, 否则用默认值
const open = async (row: any) => {
	visible.value = true;
	taskId.value = row.id;
	form.params = {};
	const res: any = await GetAlgorithms();
	const algo = (res.data || []).find((a: any) => a.id === row.algorithm);
	schema.value = algo?.retrain_params_schema || {};
	for (const key of Object.keys(schema.value)) {
		const prev = row.retrain_params?.[key];
		form.params[key] = prev !== undefined && prev !== null ? prev : schema.value[key].default;
	}
};

const submit = async () => {
	try {
		await formRef.value.validate();
	} catch (e) {
		return; // 表单校验未通过, 错误已在表单内提示
	}
	if (!taskId.value) return;
	submitting.value = true;
	try {
		await RetrainTask(taskId.value, { ...form.params });
		ElMessage.success('重训任务已提交执行');
		visible.value = false;
		emit('success');
	} catch (e) {
		// 后端参数校验等失败, 错误已由请求拦截器统一提示
	} finally {
		submitting.value = false;
	}
};

defineExpose({ open });
</script>
