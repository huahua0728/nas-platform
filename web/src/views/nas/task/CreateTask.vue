<template>
	<el-dialog v-model="visible" title="创建NAS任务" width="600px" :close-on-click-modal="false" @close="resetForm">
		<el-form ref="formRef" :model="form" :rules="rules" label-width="100px">
			<el-form-item label="任务名称" prop="task_name">
				<el-input v-model="form.task_name" placeholder="不填则自动生成(算法-数据集)" clearable />
			</el-form-item>
			<el-form-item label="选择算法" prop="algorithm">
				<el-select v-model="form.algorithm" placeholder="请选择算法" style="width: 100%" @change="onAlgorithmChange">
					<el-option v-for="item in algorithms" :key="item.id" :label="item.name" :value="item.id">
						<span>{{ item.name }}</span>
						<span style="float: right; color: #8492a6; font-size: 12px">{{ item.paper }}</span>
					</el-option>
				</el-select>
			</el-form-item>
			<el-form-item label="选择数据集" prop="dataset">
				<el-select v-model="form.dataset" placeholder="请选择数据集" style="width: 100%">
					<el-option v-for="item in datasets" :key="item.id" :label="item.name" :value="item.id">
						<span>{{ item.name }}</span>
						<span style="float: right; color: #8492a6; font-size: 12px">{{ item.num_classes }}类 / {{ item.image_size }}x{{ item.image_size }}</span>
					</el-option>
				</el-select>
			</el-form-item>

			<!-- 根据算法 params_schema 动态渲染的参数表单 -->
			<template v-if="selectedAlgorithm">
				<el-divider content-position="left">算法参数</el-divider>
				<el-form-item v-for="(schema, key) in selectedAlgorithm.params_schema" :key="key" :label="schema.label || key">
					<el-input-number
						v-if="schema.type === 'number'"
						v-model="form.params[key]"
						:min="schema.min"
						:max="schema.max"
						:step="schema.step || 1"
						style="width: 100%"
					/>
					<el-switch v-else-if="schema.type === 'boolean'" v-model="form.params[key]" />
					<el-select v-else-if="schema.type === 'select'" v-model="form.params[key]" style="width: 100%">
						<el-option v-for="opt in schema.options" :key="opt" :label="opt" :value="opt" />
					</el-select>
					<el-input v-else v-model="form.params[key]" />
				</el-form-item>
			</template>
		</el-form>
		<template #footer>
			<el-button @click="visible = false">取消</el-button>
			<el-button type="primary" :loading="submitting" @click="submit">提交任务</el-button>
		</template>
	</el-dialog>
</template>

<script lang="ts" setup>
import { ref, reactive } from 'vue';
import { ElMessage } from 'element-plus';
import { GetAll as GetAlgorithms } from '../algorithm/api';
import { GetAll as GetDatasets } from '../dataset/api';
import { AddObj } from './api';

const emit = defineEmits(['success']);

const visible = ref(false);
const submitting = ref(false);
const formRef = ref();
const algorithms = ref<any[]>([]);
const datasets = ref<any[]>([]);
const selectedAlgorithm = ref<any>(null);

const form = reactive<any>({
	task_name: '',
	algorithm: null,
	dataset: null,
	params: {} as Record<string, any>,
});

const rules = {
	algorithm: [{ required: true, message: '请选择算法', trigger: 'change' }],
	dataset: [{ required: true, message: '请选择数据集', trigger: 'change' }],
};

// 切换算法时, 用该算法的默认参数填充表单
const onAlgorithmChange = (id: number) => {
	selectedAlgorithm.value = algorithms.value.find((a) => a.id === id) || null;
	form.params = {};
	const schema = selectedAlgorithm.value?.params_schema || {};
	for (const key of Object.keys(schema)) {
		const def = selectedAlgorithm.value?.default_params?.[key];
		form.params[key] = def !== undefined ? def : schema[key].default;
	}
};

const open = async () => {
	visible.value = true;
	const [algoRes, dsRes]: any = await Promise.all([GetAlgorithms(), GetDatasets()]);
	algorithms.value = (algoRes.data || []).filter((a: any) => a.status);
	datasets.value = (dsRes.data || []).filter((d: any) => d.status);
};

const resetForm = () => {
	form.task_name = '';
	form.algorithm = null;
	form.dataset = null;
	form.params = {};
	selectedAlgorithm.value = null;
};

const submit = async () => {
	await formRef.value.validate();
	submitting.value = true;
	try {
		await AddObj({ ...form });
		ElMessage.success('任务创建成功');
		visible.value = false;
		emit('success');
	} finally {
		submitting.value = false;
	}
};

defineExpose({ open });
</script>
