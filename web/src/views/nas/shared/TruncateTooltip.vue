<template>
	<el-tooltip
		:content="text"
		placement="top"
		:show-after="400"
		:disabled="!isOverflow"
		popper-class="nas-truncate-tooltip"
	>
		<div
			ref="textEl"
			class="nas-truncate-text"
			:class="[textClass, lines > 1 ? 'is-multiline' : 'is-single']"
			:style="lines > 1 ? { WebkitLineClamp: lines } : undefined"
		>
			<slot>{{ text }}</slot>
		</div>
	</el-tooltip>
</template>

<script lang="ts" setup>
import { computed, nextTick, onBeforeUnmount, onMounted, ref, useAttrs, watch } from 'vue';

defineOptions({ inheritAttrs: false });

const attrs = useAttrs();
const textClass = computed(() => attrs.class);

const props = withDefaults(
	defineProps<{
		text?: string;
		lines?: number;
	}>(),
	{ lines: 2 },
);

const textEl = ref<HTMLElement>();
const isOverflow = ref(false);
let observer: ResizeObserver | null = null;

const checkOverflow = () => {
	const el = textEl.value;
	if (!el) {
		isOverflow.value = false;
		return;
	}
	isOverflow.value = el.scrollHeight > el.clientHeight + 1 || el.scrollWidth > el.clientWidth + 1;
};

onMounted(() => {
	nextTick(checkOverflow);
	if (typeof ResizeObserver !== 'undefined' && textEl.value) {
		observer = new ResizeObserver(checkOverflow);
		observer.observe(textEl.value);
	}
});

onBeforeUnmount(() => {
	observer?.disconnect();
});

watch(
	() => props.text,
	() => nextTick(checkOverflow),
);
</script>

<style scoped lang="scss">
:deep(.el-tooltip__trigger) {
	display: block;
	min-width: 0;
	width: 100%;
}

.nas-truncate-text {
	overflow: hidden;
	word-break: break-word;
	line-height: 1.5;
	width: 100%;

	&.is-single {
		white-space: nowrap;
		text-overflow: ellipsis;
	}

	&.is-multiline {
		display: -webkit-box;
		-webkit-box-orient: vertical;
	}
}
</style>

<style lang="scss">
/* popper 挂载到 body, 需全局样式 */
.nas-truncate-tooltip {
	max-width: 320px !important;

	.el-popper__arrow {
		display: block;
	}

	&,
	.el-tooltip__content {
		white-space: normal !important;
		word-break: break-word;
		line-height: 1.5;
	}
}
</style>
