<template>
  <div class="rack-header" :class="{ 'rack-header_dense': dense }">
    <div class="rack-header-part-1">
      <div
        class="rack-header-part-1-line"
        :style="{
          backgroundColor: viewType === 'front' ? '#A4FFF8' : '#FFFFFF'
        }"
      ></div>
    </div>

    <div
      class="rack-header-part-2"
      :class="{ 'rack-header-part-2_dense': dense }"
      :style="{
        padding: viewType === 'front' ? (dense ? '0 6px' : '0 8px') : (dense ? '0 18px' : '0 22px')
      }"
    >
      <div
        v-if="viewType === 'front'"
        class="rack-header-part-2-left"
      >
        <RackHeaderCircle/>
        <RackHeaderCircle/>
        <RackHeaderCircle/>
      </div>

      <div v-if="!dense" class="rack-header-part-2-right">
        <div
          v-for="(item) in 300"
          :key="item"
          class="rack-header-part-2-right-item"
        >
        </div>
      </div>
    </div>
  </div>
</template>

<script>
import RackHeaderCircle from './rackHeaderCircle.vue'

export default {
  name: 'RackHeader',
  components: {
    RackHeaderCircle
  },
  props: {
    viewType: {
      type: String,
      default: 'front'
    },
    // 用渐变背景代替 300 个散热孔节点，供机架前视图总览批量渲染时使用
    dense: {
      type: Boolean,
      default: false
    }
  }
}
</script>

<style lang="less" scoped>
.rack-header {
  width: 100%;
  border-top-left-radius: 4px;
  border-top-right-radius: 4px;
  overflow: hidden;

  &-part-1 {
    height: 5px;
    width: 100%;
    background-color: #3D4151;
    padding-top: 3px;

    &-line {
      width: 100%;
      height: 0.5px;
    }
  }

  &-part-2 {
    height: 21px;
    width: 100%;
    background-color: #86909C;
    border-bottom: solid 1px #FFFFFF;
    display: flex;
    align-items: center;
    padding: 0 8px;

    &-left {
      display: flex;
      align-items: center;
      column-gap: 5px;
      margin-right: 7px;
      flex-shrink: 0;
    }

    &-right {
      display: flex;
      flex-wrap: wrap;
      gap: 2px;
      width: 100%;
      height: 10px;
      overflow: hidden;

      &-item {
        width: 1px;
        height: 1px;
        background-color: #C8CDD2;
        flex-shrink: 0;
      }
    }

    &_dense {
      background-image:
        radial-gradient(circle at 1px 1px, #C8CDD2 0.6px, transparent 0.7px),
        radial-gradient(circle at 1px 1px, #C8CDD2 0.6px, transparent 0.7px);
      background-size: 12px 5px, 12px 5px;
      background-position: 0 6px, 6px 12px;
      background-repeat: repeat;
    }
  }

  // 总览页机架整体缩小，顶部结构同步收窄
  &_dense {
    .rack-header-part-1 {
      height: 3px;
      padding-top: 2px;
    }

    .rack-header-part-2 {
      height: 9px;

      &-left {
        column-gap: 3px;
        margin-right: 4px;
        transform: scale(0.7);
        transform-origin: left center;
      }
    }
  }
}
</style>
