<template>
  <div class="agent-layout">
    <!-- 顶部 Header -->
    <a-layout-header class="agent-header">
      <div class="header-content">
        <div class="logo">
          <div class="logo-icon-wrap">
            <icon-mobile class="logo-icon" />
          </div>
          <span class="title">智能Agent控制台</span>
          <a-tag color="arcoblue" size="small" class="version-tag">v1.0</a-tag>
        </div>
        <div class="header-actions">
          <a-tooltip content="设置">
            <a-button type="text" class="header-btn" @click="showSettings = true">
              <icon-settings />
            </a-button>
          </a-tooltip>
        </div>
      </div>
    </a-layout-header>

    <!-- 主体区域 -->
    <a-layout class="main-layout">
      <!-- 左侧 Sider - 设备连接情况 -->
      <a-layout-sider class="device-sider" :width="280">
        <div class="sider-content">
          <!-- 设备连接标题 -->
          <div class="sider-title">
            <div class="sider-icon-wrap wifi">
              <icon-wifi class="sider-icon" />
            </div>
            <span>设备连接</span>
          </div>

          <!-- 设备选择下拉框 -->
          <div class="device-select-area">
            <a-select
              v-model="selectedDevice"
              placeholder="选择设备"
              class="device-select"
              @change="onDeviceChange"
            >
              <a-option
                v-for="device in deviceList"
                :key="device.sn"
                :value="device.sn"
              >
                <div class="device-option">
                  <span class="device-name">{{ device.model || device.sn }}</span>
                  <a-tag
                    :color="device.status === 'connected' ? 'green' : 'red'"
                    size="small"
                    class="device-status"
                  >
                    {{ device.status === 'connected' ? '在线' : device.status === 'unauthorized' ? '未授权' : '离线' }}
                  </a-tag>
                </div>
              </a-option>
            </a-select>

            <a-tooltip content="刷新设备">
              <a-button type="primary" size="small" @click="refreshDevices" class="refresh-btn" :loading="isRefreshingDevices">
                <icon-refresh />
              </a-button>
            </a-tooltip>
          </div>

          <!-- 当前设备信息 -->
          <transition name="fade-slide">
            <div v-if="currentDevice" class="device-info">
              <div class="info-item">
                <div class="info-icon-wrap">
                  <icon-mobile class="info-icon" />
                </div>
                <div class="info-text">
                  <span class="info-label">设备型号</span>
                  <span class="info-value">{{ currentDevice.model || '未知' }}</span>
                </div>
              </div>
              <div class="info-item">
                <div class="info-icon-wrap">
                  <icon-idcard class="info-icon" />
                </div>
                <div class="info-text">
                  <span class="info-label">设备SN</span>
                  <span class="info-value sn-text">{{ currentDevice.sn }}</span>
                </div>
              </div>
              <div class="info-item">
                <div class="info-icon-wrap">
                  <icon-code-block class="info-icon" />
                </div>
                <div class="info-text">
                  <span class="info-label">Android版本</span>
                  <span class="info-value">{{ currentDevice.android_version || '未知' }}</span>
                </div>
              </div>
              <div class="info-item">
                <div class="info-icon-wrap">
                  <icon-thunderbolt class="info-icon" />
                </div>
                <div class="info-text">
                  <span class="info-label">电池电量</span>
                  <span class="info-value">
                    <a-progress
                      :percent="currentDevice.battery || 0"
                      :color="getBatteryColor(currentDevice.battery)"
                      size="small"
                      :stroke-width="6"
                    />
                  </span>
                </div>
              </div>
              <div class="info-item">
                <div class="info-icon-wrap">
                  <icon-check-circle class="info-icon" />
                </div>
                <div class="info-text">
                  <span class="info-label">连接状态</span>
                  <span class="info-value">
                    <a-badge
                      :status="currentDevice.status === 'connected' ? 'success' : 'error'"
                      :text="currentDevice.status === 'connected' ? '已连接' : currentDevice.status === 'unauthorized' ? '未授权' : '离线'"
                    />
                  </span>
                </div>
              </div>
            </div>
          </transition>

          <!-- 无设备提示 -->
          <div v-if="!isRefreshingDevices && deviceList.length === 0" class="no-device-hint">
            <div class="empty-illustration">
              <icon-mobile class="empty-icon" />
              <div class="empty-pulse"></div>
            </div>
            <div class="empty-title">未检测到设备</div>
            <div class="hint-text">
              请通过 USB 连接手机并开启 USB 调试
            </div>
          </div>

          <!-- 快捷操作 -->
          <div class="quick-actions">
            <div class="sider-title">
              <div class="sider-icon-wrap apps">
                <icon-apps class="sider-icon" />
              </div>
              <span>快捷操作</span>
            </div>
            <a-space direction="vertical" fill class="action-btns">
              <a-button type="outline" long @click="exploreDevice" class="action-btn-item">
                <template #icon><icon-search /></template>
                探索设备功能
              </a-button>
              <a-button type="outline" long @click="showPaths" class="action-btn-item">
                <template #icon><icon-list /></template>
                查看功能路径
              </a-button>
              <a-button type="outline" long @click="calibrateDevice" class="action-btn-item">
                <template #icon><icon-check-circle /></template>
                设备校准
              </a-button>
            </a-space>
          </div>
        </div>
      </a-layout-sider>

      <!-- 右侧 Content - 聊天区域 -->
      <a-layout-content class="chat-content">
        <div class="chat-container">
          <!-- 消息列表 -->
          <div class="message-list" ref="messageListRef">
            <div
              v-for="(msg, index) in messages"
              :key="index"
              class="message-item"
              :class="{ 'message-self': msg.role === 'user' }"
            >
              <!-- 头像 -->
              <div class="message-avatar">
                <a-avatar v-if="msg.role === 'assistant'" :style="{ backgroundColor: '#165DFF' }" class="avatar-assistant">
                  <icon-robot />
                </a-avatar>
                <a-avatar v-else :style="{ backgroundColor: '#00B42A' }" class="avatar-user">
                  <icon-user />
                </a-avatar>
              </div>

              <!-- 气泡 -->
              <div class="message-bubble">
                <div class="message-content" v-html="formatMessage(msg.content)"></div>
                <div class="message-time">{{ formatTime(msg.time) }}</div>
              </div>
            </div>

            <!-- 加载中 -->
            <transition name="fade">
              <div v-if="isLoading" class="message-item">
                <div class="message-avatar">
                  <a-avatar :style="{ backgroundColor: '#165DFF' }" class="avatar-assistant">
                    <icon-robot />
                  </a-avatar>
                </div>
                <div class="message-bubble loading">
                  <div class="typing-indicator">
                    <span class="dot"></span>
                    <span class="dot"></span>
                    <span class="dot"></span>
                  </div>
                  <span class="loading-text">思考中...</span>
                </div>
              </div>
            </transition>
          </div>
        </div>
      </a-layout-content>
    </a-layout>

    <!-- 底部 Footer - 输入框 -->
    <a-layout-footer class="chat-footer">
      <div class="input-area">
        <a-textarea
          v-model="inputMessage"
          placeholder="输入指令，例如：设置锁屏密码为12369..."
          class="chat-input"
          :auto-size="{ minRows: 1, maxRows: 4 }"
          @keydown.enter.exact.prevent="sendMessage"
        />
        <div class="input-actions">
          <a-tooltip content="上传文件">
            <a-upload
              action="/"
              :auto-upload="false"
              :show-file-list="false"
              @change="onFileSelect"
            >
              <a-button type="text" class="action-btn">
                <icon-image />
              </a-button>
            </a-upload>
          </a-tooltip>
          <a-button
            type="primary"
            shape="circle"
            class="send-btn"
            :disabled="!inputMessage.trim() || isLoading"
            @click="sendMessage"
          >
            <icon-send />
          </a-button>
        </div>
      </div>
      <div class="footer-hint">
        <span>按 Enter 发送，Shift + Enter 换行</span>
        <span v-if="selectedDevice" class="device-hint">
          <icon-check-circle-fill class="hint-icon" />
          当前设备: {{ selectedDevice }}
        </span>
        <span v-else class="device-hint warning">
          <icon-exclamation-circle-fill class="hint-icon" />
          未选择设备
        </span>
      </div>
    </a-layout-footer>

    <!-- 设置弹窗 -->
    <a-modal v-model:visible="showSettings" title="设置" @ok="saveSettings" class="settings-modal">
      <a-form :model="settings" layout="vertical">
        <a-form-item label="API Key">
          <a-input-password v-model="settings.apiKey" placeholder="输入豆包API Key" />
        </a-form-item>
        <a-form-item label="模型">
          <a-select v-model="settings.model">
            <a-option value="ep-20260408173353-bdv6t">豆包默认模型</a-option>
          </a-select>
        </a-form-item>
        <a-form-item label="最大探索深度">
          <a-slider v-model="settings.maxDepth" :min="3" :max="10" />
        </a-form-item>
      </a-form>
    </a-modal>

    <!-- 功能路径弹窗 -->
    <a-modal
      v-model:visible="showPathModal"
      title="已学习的功能路径"
      width="800px"
      :footer="false"
    >
      <a-table :data="learnedPaths" :columns="pathColumns" :pagination="false">
        <template #path="{ record }">
          <span class="path-text">{{ record.path }}</span>
        </template>
        <template #action="{ record }">
          <a-button type="text" size="small" @click="executePath(record)">
            执行
          </a-button>
        </template>
      </a-table>
    </a-modal>
  </div>
</template>

<script setup>
import { ref, reactive, onMounted, nextTick } from 'vue';
import { Message as ArcoMessage } from '@arco-design/web-vue';
import {
  IconMobile,
  IconSettings,
  IconWifi,
  IconRefresh,
  IconApps,
  IconSearch,
  IconList,
  IconCheckCircle,
  IconRobot,
  IconUser,
  IconImage,
  IconSend,
  IconIdcard,
  IconCodeBlock,
  IconThunderbolt,
  IconCheckCircleFill,
  IconExclamationCircleFill,
} from '@arco-design/web-vue/es/icon';

// ==================== API 基础地址 ====================
const API_BASE = '/api';

// ==================== 状态 ====================
const selectedDevice = ref('');
const currentDevice = ref(null);
const deviceList = ref([]);
const isRefreshingDevices = ref(false);

const messages = ref([
  {
    role: 'assistant',
    content: '你好！我是智能Agent助手，可以帮助你控制手机、执行自动化任务。\n\n正在检测已连接的设备...',
    time: Date.now(),
  },
]);
const inputMessage = ref('');
const isLoading = ref(false);
const messageListRef = ref(null);

const showSettings = ref(false);
const showPathModal = ref(false);
const learnedPaths = ref([]);

const settings = reactive({
  apiKey: '',
  model: 'ep-20260408173353-bdv6t',
  maxDepth: 5,
});

const pathColumns = [
  { title: '功能名称', dataIndex: 'name', width: 150 },
  { title: '路径', slotName: 'path' },
  { title: '使用次数', dataIndex: 'usage', width: 100 },
  { title: '操作', slotName: 'action', width: 80 },
];

// ==================== API 调用 ====================

/** 通过 adb devices 获取设备列表 */
async function fetchDevices() {
  isRefreshingDevices.value = true;
  try {
    const resp = await fetch(`${API_BASE}/devices`);
    const data = await resp.json();
    deviceList.value = data.devices || [];

    if (deviceList.value.length === 0) {
      messages.value.push({
        role: 'assistant',
        content: '⚠️ 未检测到已连接的设备。\n\n请确认：\n1. 手机已通过 USB 连接电脑\n2. 手机已开启「开发者选项」→「USB 调试」\n3. 已授权电脑的 USB 调试权限\n4. 已安装 ADB 并配置环境变量',
        time: Date.now(),
      });
    } else {
      const connectedCount = deviceList.value.filter(d => d.status === 'connected').length;
      const names = deviceList.value
        .filter(d => d.status === 'connected')
        .map(d => `${d.model}(${d.sn})`)
        .join('、');
      messages.value.push({
        role: 'assistant',
        content: `📡 检测到 ${connectedCount} 台设备：${names}\n\n请在左侧下拉框中选择要控制的设备。`,
        time: Date.now(),
      });
    }
    scrollToBottom();
  } catch (err) {
    console.error('获取设备列表失败:', err);
    ArcoMessage.error('获取设备列表失败，请检查后端服务是否启动');
  } finally {
    isRefreshingDevices.value = false;
  }
}

/** 发送聊天消息到后端 Agent */
async function sendChatMessage(userMsg, deviceSn) {
  try {
    const resp = await fetch(`${API_BASE}/chat`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ message: userMsg, device_sn: deviceSn }),
    });
    const data = await resp.json();
    return data.response || '（无响应）';
  } catch (err) {
    console.error('聊天请求失败:', err);
    return `❌ 请求失败：${err.message}\n\n请确认后端服务已启动（python -m uvicorn api.server:app --reload --port 8000）`;
  }
}

// ==================== 事件处理 ====================

const onDeviceChange = (sn) => {
  currentDevice.value = deviceList.value.find(d => d.sn === sn);
  const device = currentDevice.value;
  if (device) {
    const statusText = device.status === 'connected' ? '已连接' : device.status;
    messages.value.push({
      role: 'assistant',
      content: `✅ 已选择设备\n- 型号：${device.model}\n- SN：${device.sn}\n- Android：${device.android_version}\n- 状态：${statusText}\n\n现在你可以输入指令来控制这部手机了！`,
      time: Date.now(),
    });
  }
  scrollToBottom();
};

const refreshDevices = () => {
  fetchDevices();
};

const getBatteryColor = (level) => {
  if (level > 60) return '#00B42A';
  if (level > 20) return '#FF7D00';
  return '#F53F3F';
};

const sendMessage = async () => {
  if (!inputMessage.value.trim() || isLoading.value) return;
  if (!selectedDevice.value) {
    messages.value.push({
      role: 'assistant',
      content: '⚠️ 请先在左侧选择设备！',
      time: Date.now(),
    });
    scrollToBottom();
    return;
  }

  const userMsg = inputMessage.value.trim();
  messages.value.push({ role: 'user', content: userMsg, time: Date.now() });
  inputMessage.value = '';
  isLoading.value = true;
  scrollToBottom();

  // 调用后端 Agent
  const response = await sendChatMessage(userMsg, selectedDevice.value);

  messages.value.push({ role: 'assistant', content: response, time: Date.now() });
  isLoading.value = false;
  scrollToBottom();
};

const formatMessage = (content) => {
  return content
    .replace(/\n/g, '<br>')
    .replace(/```([\s\S]*?)```/g, '<pre><code>$1</code></pre>')
    .replace(/`([^`]+)`/g, '<code>$1</code>');
};

const formatTime = (timestamp) => {
  const date = new Date(timestamp);
  return `${date.getHours().toString().padStart(2, '0')}:${date.getMinutes().toString().padStart(2, '0')}`;
};

const scrollToBottom = () => {
  nextTick(() => {
    if (messageListRef.value) {
      messageListRef.value.scrollTop = messageListRef.value.scrollHeight;
    }
  });
};

const onFileSelect = (fileList) => {
  console.log('Selected files:', fileList);
};

const saveSettings = () => {
  showSettings.value = false;
};

const exploreDevice = () => {
  if (!selectedDevice.value) {
    messages.value.push({ role: 'assistant', content: '⚠️ 请先选择设备！', time: Date.now() });
    scrollToBottom();
    return;
  }
  inputMessage.value = `探索设备 ${currentDevice.value?.model || selectedDevice.value} 的所有功能路径`;
  sendMessage();
};

const showPaths = () => {
  learnedPaths.value = [
    { name: '锁屏密码', path: '设置 → 安全 → 锁屏密码', usage: 5 },
    { name: '蓝牙开关', path: '设置 → 蓝牙', usage: 12 },
    { name: '显示亮度', path: '设置 → 显示 → 亮度', usage: 3 },
  ];
  showPathModal.value = true;
};

const calibrateDevice = () => {
  if (!selectedDevice.value) {
    messages.value.push({ role: 'assistant', content: '⚠️ 请先选择设备！', time: Date.now() });
    scrollToBottom();
    return;
  }
  inputMessage.value = `校准设备 ${currentDevice.value?.model || selectedDevice.value}`;
  sendMessage();
};

const executePath = (path) => {
  inputMessage.value = `执行功能: ${path.name}`;
  showPathModal.value = false;
  sendMessage();
};

// ==================== 初始化 ====================
onMounted(() => {
  // 页面加载后自动获取设备列表
  fetchDevices();
});
</script>

<style scoped>
/* ==================== 全局变量 ==================== */
.agent-layout {
  --primary: #165DFF;
  --primary-light: #6AA1FF;
  --primary-dark: #0e42d2;
  --success: #00B42A;
  --warning: #FF7D00;
  --danger: #F53F3F;
  --bg-main: #f2f3f5;
  --bg-white: #ffffff;
  --bg-gray: #f7f8fa;
  --bg-card: #ffffff;
  --border: #e5e6eb;
  --border-light: #f2f3f5;
  --text-primary: #1d2129;
  --text-secondary: #4e5969;
  --text-muted: #86909c;
  --text-disabled: #c9cdd4;
  --shadow-sm: 0 1px 2px rgba(0, 0, 0, 0.04);
  --shadow-md: 0 4px 12px rgba(0, 0, 0, 0.06);
  --shadow-lg: 0 8px 24px rgba(0, 0, 0, 0.08);
  --shadow-xl: 0 12px 36px rgba(0, 0, 0, 0.1);
  --radius-sm: 6px;
  --radius-md: 10px;
  --radius-lg: 14px;
  --radius-xl: 20px;

  height: 100vh;
  display: flex;
  flex-direction: column;
  background-color: var(--bg-main);
  font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, 'PingFang SC', 'Microsoft YaHei', sans-serif;
}

/* ==================== Header ==================== */
.agent-header {
  height: 60px;
  background: linear-gradient(135deg, #165DFF 0%, #4080FF 50%, #6AA1FF 100%);
  padding: 0 24px;
  flex-shrink: 0;
  box-shadow: 0 2px 12px rgba(22, 93, 255, 0.25);
  position: relative;
  z-index: 10;
}

.agent-header::after {
  content: '';
  position: absolute;
  bottom: 0;
  left: 0;
  right: 0;
  height: 1px;
  background: linear-gradient(90deg, transparent, rgba(255,255,255,0.3), transparent);
}

.header-content {
  display: flex;
  justify-content: space-between;
  align-items: center;
  height: 100%;
}

.logo {
  display: flex;
  align-items: center;
  gap: 12px;
}

.logo-icon-wrap {
  width: 38px;
  height: 38px;
  border-radius: var(--radius-md);
  background: rgba(255, 255, 255, 0.18);
  backdrop-filter: blur(8px);
  display: flex;
  align-items: center;
  justify-content: center;
  border: 1px solid rgba(255, 255, 255, 0.2);
}

.logo-icon {
  font-size: 22px;
  color: #fff;
}

.title {
  font-size: 18px;
  font-weight: 700;
  color: #fff;
  letter-spacing: 0.5px;
}

.version-tag {
  margin-left: 4px;
  border-radius: 10px;
  font-size: 11px;
}

.header-actions {
  display: flex;
  gap: 4px;
}

.header-btn {
  color: rgba(255, 255, 255, 0.85) !important;
  width: 38px !important;
  height: 38px !important;
  border-radius: var(--radius-md) !important;
  transition: all 0.2s ease;
}

.header-btn:hover {
  background: rgba(255, 255, 255, 0.15) !important;
  color: #fff !important;
}

/* ==================== Main Layout ==================== */
.main-layout {
  flex: 1;
  overflow: hidden;
}

/* ==================== Sider ==================== */
.device-sider {
  background: var(--bg-white);
  border-right: 1px solid var(--border-light);
  box-shadow: 2px 0 8px rgba(0, 0, 0, 0.02);
}

.sider-content {
  padding: 20px 16px;
  height: 100%;
  overflow-y: auto;
}

/* 自定义滚动条 */
.sider-content::-webkit-scrollbar {
  width: 4px;
}

.sider-content::-webkit-scrollbar-track {
  background: transparent;
}

.sider-content::-webkit-scrollbar-thumb {
  background: var(--text-disabled);
  border-radius: 4px;
}

.sider-content::-webkit-scrollbar-thumb:hover {
  background: var(--text-muted);
}

.sider-title {
  display: flex;
  align-items: center;
  gap: 10px;
  font-size: 15px;
  font-weight: 600;
  color: var(--text-primary);
  margin-bottom: 16px;
}

.sider-icon-wrap {
  width: 32px;
  height: 32px;
  border-radius: var(--radius-sm);
  display: flex;
  align-items: center;
  justify-content: center;
  flex-shrink: 0;
}

.sider-icon-wrap.wifi {
  background: linear-gradient(135deg, #e8f3ff, #d4e8ff);
}

.sider-icon-wrap.apps {
  background: linear-gradient(135deg, #e8ffea, #d4ffe0);
}

.sider-icon {
  font-size: 16px;
  color: var(--primary);
}

.sider-icon-wrap.apps .sider-icon {
  color: var(--success);
}

.device-select-area {
  display: flex;
  gap: 8px;
  margin-bottom: 16px;
}

.device-select {
  flex: 1;
}

.device-select :deep(.arco-select-view-single) {
  border-radius: var(--radius-md);
  border-color: var(--border);
  transition: all 0.2s ease;
}

.device-select :deep(.arco-select-view-single:hover) {
  border-color: var(--primary-light);
}

.device-select :deep(.arco-select-view-single.arco-select-view-focus) {
  border-color: var(--primary);
  box-shadow: 0 0 0 3px rgba(22, 93, 255, 0.1);
}

.device-option {
  display: flex;
  justify-content: space-between;
  align-items: center;
}

.device-name {
  font-size: 14px;
}

.device-status {
  margin-left: 8px;
}

.refresh-btn {
  flex-shrink: 0;
  border-radius: var(--radius-md) !important;
  min-width: 36px;
}

/* ==================== 设备信息卡片 ==================== */
.device-info {
  background: linear-gradient(135deg, #f8faff 0%, #f2f6ff 100%);
  border-radius: var(--radius-lg);
  padding: 16px;
  border: 1px solid rgba(22, 93, 255, 0.08);
  box-shadow: var(--shadow-sm);
}

.info-item {
  display: flex;
  align-items: center;
  gap: 12px;
  padding: 10px 0;
  border-bottom: 1px solid rgba(0, 0, 0, 0.04);
}

.info-item:last-child {
  border-bottom: none;
  padding-bottom: 0;
}

.info-item:first-child {
  padding-top: 0;
}

.info-icon-wrap {
  width: 30px;
  height: 30px;
  border-radius: var(--radius-sm);
  background: rgba(22, 93, 255, 0.06);
  display: flex;
  align-items: center;
  justify-content: center;
  flex-shrink: 0;
}

.info-icon {
  font-size: 14px;
  color: var(--primary);
}

.info-text {
  flex: 1;
  display: flex;
  justify-content: space-between;
  align-items: center;
  min-width: 0;
}

.info-label {
  font-size: 12px;
  color: var(--text-muted);
  flex-shrink: 0;
}

.info-value {
  font-size: 13px;
  color: var(--text-primary);
  font-weight: 600;
  text-align: right;
}

.sn-text {
  font-size: 11px;
  font-family: 'SF Mono', 'Fira Code', monospace;
  color: var(--text-secondary);
}

/* ==================== 无设备提示 ==================== */
.no-device-hint {
  text-align: center;
  padding: 24px 0;
}

.empty-illustration {
  position: relative;
  width: 80px;
  height: 80px;
  margin: 0 auto 16px;
  display: flex;
  align-items: center;
  justify-content: center;
}

.empty-icon {
  font-size: 40px;
  color: var(--text-disabled);
  position: relative;
  z-index: 1;
}

.empty-pulse {
  position: absolute;
  width: 80px;
  height: 80px;
  border-radius: 50%;
  background: radial-gradient(circle, rgba(22, 93, 255, 0.06) 0%, transparent 70%);
  animation: pulse-ring 2s ease-in-out infinite;
}

@keyframes pulse-ring {
  0%, 100% { transform: scale(1); opacity: 1; }
  50% { transform: scale(1.2); opacity: 0.5; }
}

.empty-title {
  font-size: 14px;
  font-weight: 600;
  color: var(--text-secondary);
  margin-bottom: 8px;
}

.hint-text {
  font-size: 12px;
  color: var(--text-muted);
  margin-top: 4px;
  line-height: 1.5;
}

/* ==================== 快捷操作 ==================== */
.quick-actions {
  margin-top: 20px;
}

.action-btns {
  gap: 8px;
}

.action-btn-item {
  border-radius: var(--radius-md) !important;
  justify-content: flex-start !important;
  font-size: 13px !important;
  transition: all 0.2s ease;
  border-color: var(--border) !important;
}

.action-btn-item:hover {
  border-color: var(--primary-light) !important;
  color: var(--primary) !important;
  background: rgba(22, 93, 255, 0.02) !important;
}

/* ==================== Chat Content ==================== */
.chat-content {
  background: var(--bg-main);
  padding: 0;
  display: flex;
  flex-direction: column;
  position: relative;
}

.chat-container {
  flex: 1;
  display: flex;
  flex-direction: column;
  overflow: hidden;
}

.message-list {
  flex: 1;
  overflow-y: auto;
  padding: 24px 28px;
  display: flex;
  flex-direction: column;
  gap: 20px;
}

/* 自定义滚动条 */
.message-list::-webkit-scrollbar {
  width: 5px;
}

.message-list::-webkit-scrollbar-track {
  background: transparent;
}

.message-list::-webkit-scrollbar-thumb {
  background: rgba(0, 0, 0, 0.1);
  border-radius: 5px;
}

.message-list::-webkit-scrollbar-thumb:hover {
  background: rgba(0, 0, 0, 0.18);
}

.message-item {
  display: flex;
  gap: 12px;
  align-items: flex-start;
  animation: message-in 0.3s ease-out;
}

@keyframes message-in {
  from {
    opacity: 0;
    transform: translateY(8px);
  }
  to {
    opacity: 1;
    transform: translateY(0);
  }
}

.message-self {
  flex-direction: row-reverse;
}

.message-avatar {
  flex-shrink: 0;
}

.avatar-assistant,
.avatar-user {
  box-shadow: var(--shadow-sm);
  transition: transform 0.2s ease;
}

.avatar-assistant:hover,
.avatar-user:hover {
  transform: scale(1.08);
}

/* ==================== 气泡 ==================== */
.message-bubble {
  max-width: 68%;
  padding: 14px 18px;
  border-radius: var(--radius-lg) var(--radius-lg) var(--radius-lg) 4px;
  background: var(--bg-white);
  box-shadow: var(--shadow-md);
  position: relative;
  transition: box-shadow 0.2s ease;
}

.message-bubble:hover {
  box-shadow: var(--shadow-lg);
}

.message-self .message-bubble {
  background: linear-gradient(135deg, #95ec69 0%, #a8f085 100%);
  border-radius: var(--radius-lg) var(--radius-lg) 4px var(--radius-lg);
  box-shadow: 0 2px 10px rgba(149, 236, 105, 0.2);
}

.message-self .message-bubble:hover {
  box-shadow: 0 4px 16px rgba(149, 236, 105, 0.3);
}

.message-content {
  font-size: 14px;
  line-height: 1.7;
  color: var(--text-primary);
  word-break: break-word;
}

.message-content :deep(pre) {
  background: #1e1e2e;
  color: #cdd6f4;
  padding: 14px 16px;
  border-radius: var(--radius-sm);
  overflow-x: auto;
  margin: 10px 0;
  font-family: 'SF Mono', 'Fira Code', 'Cascadia Code', monospace;
  font-size: 13px;
  line-height: 1.5;
  border: 1px solid rgba(255, 255, 255, 0.06);
}

.message-content :deep(code) {
  background: rgba(22, 93, 255, 0.08);
  color: var(--primary-dark);
  padding: 2px 8px;
  border-radius: 4px;
  font-family: 'SF Mono', 'Fira Code', monospace;
  font-size: 13px;
}

.message-content :deep(pre code) {
  background: transparent;
  color: inherit;
  padding: 0;
  border-radius: 0;
}

.message-time {
  font-size: 11px;
  color: var(--text-muted);
  margin-top: 6px;
  text-align: right;
  opacity: 0.7;
}

/* ==================== 加载动画 ==================== */
.message-bubble.loading {
  display: flex;
  align-items: center;
  gap: 12px;
  background: var(--bg-white);
  padding: 16px 20px;
}

.typing-indicator {
  display: flex;
  gap: 4px;
  align-items: center;
}

.typing-indicator .dot {
  width: 8px;
  height: 8px;
  border-radius: 50%;
  background: var(--primary);
  animation: typing-bounce 1.4s infinite ease-in-out;
}

.typing-indicator .dot:nth-child(1) {
  animation-delay: 0s;
}

.typing-indicator .dot:nth-child(2) {
  animation-delay: 0.2s;
}

.typing-indicator .dot:nth-child(3) {
  animation-delay: 0.4s;
}

@keyframes typing-bounce {
  0%, 60%, 100% {
    transform: translateY(0);
    opacity: 0.4;
  }
  30% {
    transform: translateY(-6px);
    opacity: 1;
  }
}

.loading-text {
  font-size: 13px;
  color: var(--text-muted);
  font-weight: 500;
}

/* ==================== Footer ==================== */
.chat-footer {
  height: auto;
  background: var(--bg-white);
  border-top: 1px solid var(--border-light);
  padding: 16px 28px 12px;
  flex-shrink: 0;
}

.input-area {
  display: flex;
  gap: 10px;
  align-items: flex-end;
  background: var(--bg-gray);
  border-radius: var(--radius-lg);
  padding: 10px 14px;
  border: 1.5px solid transparent;
  transition: all 0.25s ease;
  box-shadow: var(--shadow-sm);
}

.input-area:focus-within {
  background: var(--bg-white);
  border-color: var(--primary);
  box-shadow: 0 0 0 3px rgba(22, 93, 255, 0.08), var(--shadow-md);
}

.chat-input {
  flex: 1;
  border: none;
  background: transparent;
  resize: none;
}

.chat-input :deep(.arco-textarea) {
  background: transparent !important;
  border: none !important;
  padding: 0 !important;
  font-size: 14px;
  color: var(--text-primary);
  line-height: 1.6;
}

.chat-input :deep(.arco-textarea:focus) {
  box-shadow: none !important;
}

.chat-input :deep(.arco-textarea::placeholder) {
  color: var(--text-disabled);
}

.input-actions {
  display: flex;
  gap: 4px;
  align-items: center;
  padding-bottom: 2px;
}

.action-btn {
  color: var(--text-muted) !important;
  width: 36px !important;
  height: 36px !important;
  border-radius: var(--radius-md) !important;
  transition: all 0.2s ease;
}

.action-btn:hover {
  color: var(--primary) !important;
  background: rgba(22, 93, 255, 0.06) !important;
}

.send-btn {
  width: 40px !important;
  height: 40px !important;
  display: flex;
  align-items: center;
  justify-content: center;
  box-shadow: 0 2px 8px rgba(22, 93, 255, 0.3);
  transition: all 0.2s ease;
}

.send-btn:hover:not(:disabled) {
  transform: translateY(-1px);
  box-shadow: 0 4px 14px rgba(22, 93, 255, 0.4);
}

.send-btn:active:not(:disabled) {
  transform: translateY(0);
}

.send-btn:disabled {
  opacity: 0.5;
  box-shadow: none;
}

.footer-hint {
  display: flex;
  justify-content: space-between;
  margin-top: 8px;
  font-size: 12px;
  color: var(--text-disabled);
  padding: 0 4px;
}

.device-hint {
  color: var(--primary);
  display: flex;
  align-items: center;
  gap: 4px;
  font-weight: 500;
}

.hint-icon {
  font-size: 14px;
}

.device-hint.warning {
  color: var(--danger);
}

/* ==================== 过渡动画 ==================== */
.fade-enter-active,
.fade-leave-active {
  transition: opacity 0.3s ease;
}

.fade-enter-from,
.fade-leave-to {
  opacity: 0;
}

.fade-slide-enter-active {
  transition: all 0.35s cubic-bezier(0.4, 0, 0.2, 1);
}

.fade-slide-leave-active {
  transition: all 0.25s ease;
}

.fade-slide-enter-from {
  opacity: 0;
  transform: translateY(-8px);
}

.fade-slide-leave-to {
  opacity: 0;
  transform: translateY(8px);
}

/* ==================== Path Modal ==================== */
.path-text {
  color: var(--text-secondary);
  font-size: 13px;
  font-family: 'SF Mono', 'Fira Code', monospace;
}

/* ==================== 响应式 ==================== */
@media (max-width: 1024px) {
  .message-bubble {
    max-width: 80%;
  }
}

@media (max-width: 768px) {
  .agent-header {
    padding: 0 16px;
  }

  .title {
    font-size: 16px;
  }

  .message-list {
    padding: 16px;
  }

  .message-bubble {
    max-width: 85%;
  }

  .chat-footer {
    padding: 12px 16px 8px;
  }
}
</style>
