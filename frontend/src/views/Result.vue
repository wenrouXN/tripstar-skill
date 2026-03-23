<template>
  <div class="result-container">
    <div class="lower-shade"></div>

    <NavBar @brand-click="goBack" @cta-click="goBack" />

    <main class="result-main">
      <!-- 加载状态 -->
      <div v-if="loading" class="loading-state-panel">
        <a-spin size="large" :tip="loadingMessage" />
        <div class="loading-progress" v-if="loadingProgress > 0">
          <a-progress :percent="loadingProgress" :show-info="true" />
        </div>
      </div>

      <!-- 错误状态 -->
      <div v-else-if="error" class="error-state-panel">
        <a-result
          status="error"
          :title="t('result.error.title')"
          :sub-title="error"
        >
          <template #extra>
            <a-button type="primary" @click="goBack">{{ t('result.backCreateTrip') }}</a-button>
            <a-button @click="retryLoad">{{ t('result.retry') }}</a-button>
          </template>
        </a-result>
      </div>

      <div v-else-if="tripPlan" class="content-wrapper">
        <div class="top-switch-nav">
          <div class="top-switch-menu-wrap">
            <a-menu class="top-switch-menu" mode="horizontal" :selected-keys="[activeSection]" @click="scrollToSection">
              <a-menu-item key="overview">
                <span>{{ t('result.side.overview') }}</span>
              </a-menu-item>
              <a-menu-item key="budget" v-if="tripPlan.budget">
                <span>{{ t('result.side.budget') }}</span>
              </a-menu-item>
              <a-menu-item key="map">
                <span>{{ t('result.side.map') }}</span>
              </a-menu-item>
              <a-menu-item key="days">
                <span>{{ t('result.side.days') }}</span>
              </a-menu-item>
              <a-menu-item key="knowledge-graph">
                <span>{{ t('result.side.graph') }}</span>
              </a-menu-item>
              <a-menu-item key="weather" v-if="tripPlan.weather_info && tripPlan.weather_info.length > 0">
                <span>{{ t('result.side.weather') }}</span>
              </a-menu-item>
            </a-menu>
          </div>

          <div class="top-switch-actions">
            <a-space size="middle" wrap>
              <a-button v-if="!editMode" @click="toggleEditMode" type="default">
                {{ t('result.editTrip') }}
              </a-button>
              <a-button v-else @click="saveChanges" type="primary">
                {{ t('result.saveChanges') }}
              </a-button>
              <a-button v-if="editMode" @click="cancelEdit" type="default">
                {{ t('result.cancelEdit') }}
              </a-button>

              <a-dropdown v-if="!editMode">
                <template #overlay>
                  <a-menu>
                    <a-menu-item key="image" @click="exportAsImage">
                      {{ t('result.exportImage') }}
                    </a-menu-item>
                    <a-menu-item key="pdf" @click="exportAsPDF">
                      {{ t('result.exportPdf') }}
                    </a-menu-item>
                  </a-menu>
                </template>
                <a-button type="default">
                  {{ t('result.exportTrip') }} <DownOutlined />
                </a-button>
              </a-dropdown>
            </a-space>
          </div>
        </div>

      <!-- 主内容区 -->
      <div class="main-content">
        <a-card
          v-show="activeSection === 'overview'"
          id="overview"
          :title="t('result.overviewTitle', { city: tripPlan.city })"
          :bordered="false"
          class="overview-card"
        >
          <div class="overview-meta">
            <span class="overview-meta-item">
              {{ t('result.dateRange', { start: tripPlan.start_date, end: tripPlan.end_date }) }}
            </span>
            <span v-if="tripPlan.overall_suggestions" class="overview-meta-item">
              {{ tripPlan.overall_suggestions }}
            </span>
          </div>

          <div v-if="overviewAttractions.length > 0" ref="overviewSwiperContainerRef" class="overview-swiper">
            <div class="swiper">
              <div class="swiper-wrapper">
                <OverviewAttractionCard
                  v-for="(item, index) in overviewAttractions"
                  :key="`${item.dayArrayIndex}-${item.order}-${item.name}`"
                  :item="item"
                  :image-src="getAttractionImage(item.name, index)"
                  :active="activeOverviewCard === index"
                  @hover="setActiveOverviewCard(index)"
                  @image-error="handleImageError"
                  @select-day="goToDayFromOverview"
                />
              </div>
            </div>
          </div>
          <a-empty v-else :description="t('common.noData')" />
        </a-card>

        <!-- 顶部信息区:预算/地图 -->
        <div class="top-info-section" v-show="['budget', 'map'].includes(activeSection)">
          <div class="left-info" v-show="activeSection === 'budget'">
            <a-card
              v-show="activeSection === 'budget' && !!tripPlan.budget"
              id="budget"
              v-if="tripPlan.budget"
              :title="t('result.budget.title')"
              :bordered="false"
              class="budget-card"
            >
              <div class="budget-grid">
                <div class="budget-item">
                  <div class="budget-label">{{ t('result.budget.attraction') }}</div>
                  <div class="budget-value">¥{{ tripPlan.budget.total_attractions }}</div>
                </div>
                <div class="budget-item">
                  <div class="budget-label">{{ t('result.budget.hotel') }}</div>
                  <div class="budget-value">¥{{ tripPlan.budget.total_hotels }}</div>
                </div>
                <div class="budget-item">
                  <div class="budget-label">{{ t('result.budget.meal') }}</div>
                  <div class="budget-value">¥{{ tripPlan.budget.total_meals }}</div>
                </div>
                <div class="budget-item">
                  <div class="budget-label">{{ t('result.budget.transport') }}</div>
                  <div class="budget-value">¥{{ tripPlan.budget.total_transportation }}</div>
                </div>
              </div>
              <div class="budget-total">
                <span class="total-label">{{ t('result.budget.total') }}</span>
                <span class="total-value">¥{{ tripPlan.budget.total }}</span>
              </div>
            </a-card>
          </div>

          <div class="right-map" v-show="activeSection === 'map'">
            <a-card id="map" :title="t('result.mapTitle')" :bordered="false" class="map-card">
              <div id="amap-container" style="width: 100%; height: 100%"></div>
            </a-card>
          </div>
        </div>

        <!-- 知识图谱 -->
        <a-card v-show="activeSection === 'knowledge-graph'" id="knowledge-graph" :title="t('result.graphTitle')" :bordered="false" class="kg-card">
          <div id="kg-chart-container" style="width: 100%; height: 600px;"></div>
          <div class="kg-legend">
            <span v-for="cat in graphCategories" :key="cat.name" class="kg-legend-item">
              <span class="kg-legend-dot" :style="{ background: getCategoryColor(cat.name) }"></span>
              {{ getCategoryLabel(cat.name) }}
            </span>
          </div>
        </a-card>

        <!-- 每日行程:可折叠 -->
        <a-card v-show="activeSection === 'days'" :title="t('result.dailyTitle')" :bordered="false" class="days-card">
          <a-collapse v-model:activeKey="activeDays" accordion>
            <a-collapse-panel
              v-for="(day, index) in tripPlan.days"
              :key="index"
              :id="`day-${index}`"
            >
              <template #header>
                <div class="day-header">
                  <span class="day-title">{{ t('common.dayNumber', { day: day.day_index + 1 }) }}</span>
                  <span class="day-date">{{ day.date }}</span>
                </div>
              </template>

              <!-- 行程基本信息 -->
              <div class="day-info">
                <div class="info-row">
                  <span class="label">{{ t('result.dayDescription') }}</span>
                  <span class="value">{{ day.description }}</span>
                </div>
                <div class="info-row">
                  <span class="label">{{ t('result.dayTransport') }}</span>
                  <span class="value">{{ day.transportation }}</span>
                </div>
                <div class="info-row">
                  <span class="label">{{ t('result.dayAccommodation') }}</span>
                  <span class="value">{{ day.accommodation }}</span>
                </div>
              </div>

              <!-- 景点安排 -->
              <a-divider orientation="left">{{ t('result.attractionTitle') }}</a-divider>
              <a-list
                :data-source="day.attractions"
                :grid="{ gutter: 16, column: 2 }"
              >
                <template #renderItem="{ item, index }">
                  <a-list-item>
                    <a-card :title="item.name" size="small" class="attraction-card">
                      <!-- 编辑模式下的操作按钮 -->
                      <template #extra v-if="editMode">
                        <a-space>
                          <a-button
                            size="small"
                            @click="moveAttraction(day.day_index, index, 'up')"
                            :disabled="index === 0"
                          >
                            Up
                          </a-button>
                          <a-button
                            size="small"
                            @click="moveAttraction(day.day_index, index, 'down')"
                            :disabled="index === day.attractions.length - 1"
                          >
                            Down
                          </a-button>
                          <a-button
                            size="small"
                            danger
                            @click="deleteAttraction(day.day_index, index)"
                          >
                            {{ t('common.delete') }}
                          </a-button>
                        </a-space>
                      </template>

                      <!-- 景点图片 -->
                      <div class="attraction-image-wrapper">
                        <img
                          :src="getAttractionImage(item.name, index)"
                          :alt="item.name"
                          class="attraction-image"
                          @error="handleImageError"
                        />
                        <div class="attraction-badge">
                          <span class="badge-number">{{ index + 1 }}</span>
                        </div>
                        <div v-if="item.ticket_price" class="price-tag">
                          ¥{{ item.ticket_price }}
                        </div>
                      </div>

                      <!-- 编辑模式下可编辑的字段 -->
                      <div v-if="editMode">
                        <p><strong>{{ t('result.fieldAddress') }}:</strong></p>
                        <a-input v-model:value="item.address" size="small" style="margin-bottom: 8px" />

                        <p><strong>{{ t('result.fieldVisitDurationMinutes') }}:</strong></p>
                        <a-input-number v-model:value="item.visit_duration" :min="10" :max="480" size="small" style="width: 100%; margin-bottom: 8px" />

                        <p><strong>{{ t('result.fieldDescription') }}:</strong></p>
                        <a-textarea v-model:value="item.description" :rows="2" size="small" style="margin-bottom: 8px" />
                      </div>

                      <!-- 查看模式 -->
                      <div v-else>
                        <p><strong>{{ t('result.fieldAddress') }}:</strong> {{ item.address }}</p>
                        <p><strong>{{ t('result.fieldVisitDuration') }}:</strong> {{ item.visit_duration }}{{ t('result.minuteUnit') }}</p>
                        <p><strong>{{ t('result.fieldDescription') }}:</strong> {{ item.description }}</p>
                        <p v-if="item.rating"><strong>{{ t('result.fieldRating') }}:</strong> {{ item.rating }}</p>
                      </div>
                    </a-card>
                  </a-list-item>
                </template>
              </a-list>

              <!-- 酒店推荐 -->
              <a-divider v-if="day.hotel" orientation="left">{{ t('result.hotelTitle') }}</a-divider>
              <a-card v-if="day.hotel" size="small" class="hotel-card">
                <template #title>
                  <span class="hotel-title">{{ day.hotel.name }}</span>
                </template>
                <a-descriptions :column="2" size="small">
                  <a-descriptions-item :label="t('result.fieldAddress')">{{ day.hotel.address }}</a-descriptions-item>
                  <a-descriptions-item :label="t('result.fieldType')">{{ day.hotel.type }}</a-descriptions-item>
                  <a-descriptions-item :label="t('result.fieldPriceRange')">{{ day.hotel.price_range }}</a-descriptions-item>
                  <a-descriptions-item :label="t('result.fieldRating')">{{ day.hotel.rating }}</a-descriptions-item>
                  <a-descriptions-item :label="t('result.fieldDistance')" :span="2">{{ day.hotel.distance }}</a-descriptions-item>
                </a-descriptions>
              </a-card>

              <!-- 餐饮安排 -->
              <a-divider orientation="left">{{ t('result.mealsTitle') }}</a-divider>
              <a-descriptions :column="1" bordered size="small">
                <a-descriptions-item
                  v-for="meal in day.meals"
                  :key="meal.type"
                  :label="getMealLabel(meal.type)"
                >
                  {{ meal.name }}
                  <span v-if="meal.description"> - {{ meal.description }}</span>
                </a-descriptions-item>
              </a-descriptions>
            </a-collapse-panel>
          </a-collapse>
        </a-card>

        <a-card
          v-show="activeSection === 'weather' && tripPlan.weather_info && tripPlan.weather_info.length > 0"
          id="weather"
          v-if="tripPlan.weather_info && tripPlan.weather_info.length > 0"
          :title="t('result.weatherTitle')"
          style="margin-top: 20px"
          :bordered="false"
        >
        <a-list
          :data-source="tripPlan.weather_info"
          :grid="{ gutter: 16, column: 3 }"
        >
          <template #renderItem="{ item }">
            <a-list-item>
              <a-card size="small" class="weather-card">
                <div class="weather-date">{{ item.date }}</div>
                <div class="weather-info-row">
                  <div>
                    <div class="weather-label">{{ t('result.weatherDay') }}</div>
                    <div class="weather-value">{{ item.day_weather }} {{ item.day_temp }}°C</div>
                  </div>
                </div>
                <div class="weather-info-row">
                  <div>
                    <div class="weather-label">{{ t('result.weatherNight') }}</div>
                    <div class="weather-value">{{ item.night_weather }} {{ item.night_temp }}°C</div>
                  </div>
                </div>
                <div class="weather-wind">
                  {{ item.wind_direction }} {{ item.wind_power }}
                </div>
              </a-card>
            </a-list-item>
          </template>
        </a-list>
        </a-card>
      </div>
      </div>

      <div v-else class="empty-state-panel">
        <a-empty :description="t('result.noTripPlan')">
          <template #description>
            <span class="empty-desc">{{ t('result.noTripPlanDesc') }}</span>
          </template>
          <a-button class="empty-back-btn" type="primary" @click="goBack">{{ t('result.backCreateTrip') }}</a-button>
        </a-empty>
      </div>
    </main>

    <!-- 回到顶部按钮 -->
    <a-back-top :visibility-height="300">
      <div class="back-top-button">
        Top
      </div>
    </a-back-top>

    <!-- AI 聊天窗口 -->
    <div class="chat-toggle-btn" @click="chatOpen = !chatOpen" :class="{ active: chatOpen }">
      {{ t('result.chat.toggle') }}
    </div>
    <transition name="chat-slide">
      <div v-show="chatOpen" class="chat-panel">
        <div class="chat-header">
          <span>{{ t('result.chat.title') }}</span>
          <button type="button" class="chat-close" @click="chatOpen = false">{{ t('common.cancel') }}</button>
        </div>
        <div class="chat-messages" ref="chatMessagesRef">
          <div v-if="chatHistory.length === 0" class="chat-empty">
            {{ t('result.chat.welcome') }}
            <div class="chat-suggestions">
              <span
                v-for="question in quickQuestions"
                :key="question.labelKey"
                class="chat-suggestion"
                @click="sendQuickQuestion(t(question.questionKey))"
              >
                {{ t(question.labelKey) }}
              </span>
            </div>
          </div>
          <div
            v-for="(msg, idx) in chatHistory"
            :key="idx"
            class="chat-bubble"
            :class="msg.role"
          >
            <div class="bubble-content">{{ msg.content }}</div>
          </div>
          <div v-if="chatLoading" class="chat-bubble assistant">
            <div class="bubble-content typing">
              <span class="dot"></span><span class="dot"></span><span class="dot"></span>
            </div>
          </div>
        </div>
        <div class="chat-input-area">
          <input
            v-model="chatInput"
            class="chat-input"
            :placeholder="t('result.chat.placeholder')"
            @keydown.enter="sendChatMessage"
            :disabled="chatLoading"
          />
          <button class="chat-send-btn" @click="sendChatMessage" :disabled="chatLoading || !chatInput.trim()">
            {{ t('result.chat.send') }}
          </button>
        </div>
      </div>
    </transition>
  </div>
</template>

<script setup lang="ts">
import { computed, ref, onMounted, onUnmounted, nextTick, watch } from 'vue'
import { useRouter, useRoute } from 'vue-router'
import { useI18n } from 'vue-i18n'
import { message } from 'ant-design-vue'
import { DownOutlined } from '@ant-design/icons-vue'
import AMapLoader from '@amap/amap-jsapi-loader'
import html2canvas from 'html2canvas'
import jsPDF from 'jspdf'
import * as echarts from 'echarts'
import Swiper from 'swiper'
import { EffectCoverflow, Keyboard, Mousewheel } from 'swiper/modules'
import NavBar from '@/components/NavBar.vue'
import OverviewAttractionCard from '@/components/OverviewAttractionCard.vue'
import type { TripPlan, KnowledgeGraphData, GraphCategory, ChatMessage } from '@/types'
import {
  getResultByTaskId,
  getResultBySessionId,
  getResultByPlanId,
  subscribeTaskProgress,
  getChatHistory,
  sendChatMessage as sendChatMessageApi
} from '@/services/api'

const router = useRouter()
const route = useRoute()
const { t } = useI18n()

// 加载状态
const loading = ref(false)
const loadingMessage = ref('')
const loadingProgress = ref(0)
const error = ref('')

// 当前加载的ID类型和值
const currentIdType = ref<'task' | 'session' | 'plan' | null>(null)
const currentId = ref('')

const tripPlan = ref<TripPlan | null>(null)
const editMode = ref(false)
const originalPlan = ref<TripPlan | null>(null)
const attractionPhotos = ref<Record<string, string>>({})
const activeSection = ref('overview')
const activeDays = ref<number[]>([0]) // 默认展开第一天
const activeOverviewCard = ref(1)
const overviewSwiperContainerRef = ref<HTMLElement | null>(null)
let map: any = null
let overviewSwiper: Swiper | null = null

// SSE 订阅实例
let sseConnection: EventSource | null = null

type OverviewAttractionItem = {
  name: string
  address: string
  visit_duration: number
  description: string
  ticket_price?: number
  dayNumber: number
  dayArrayIndex: number
  order: number
}

const overviewAttractions = computed<OverviewAttractionItem[]>(() => {
  if (!tripPlan.value) return []

  const items: OverviewAttractionItem[] = []
  tripPlan.value.days.forEach((day, dayArrayIndex) => {
    const dayNumber =
      typeof day.day_index === 'number' && Number.isFinite(day.day_index)
        ? day.day_index + 1
        : dayArrayIndex + 1

    day.attractions.forEach((attraction, order) => {
      items.push({
        name: attraction.name,
        address: attraction.address,
        visit_duration: attraction.visit_duration,
        description: attraction.description,
        ticket_price: attraction.ticket_price,
        dayNumber,
        dayArrayIndex,
        order,
      })
    })
  })
  return items
})

const destroyOverviewSwiper = () => {
  if (overviewSwiper) {
    overviewSwiper.destroy(true, true)
    overviewSwiper = null
  }
}

const initOverviewSwiper = async () => {
  await nextTick()

  if (!overviewSwiperContainerRef.value || overviewAttractions.value.length === 0) {
    destroyOverviewSwiper()
    return
  }

  const root = overviewSwiperContainerRef.value.querySelector('.swiper') as HTMLElement | null
  if (!root) return

  destroyOverviewSwiper()
  overviewSwiper = new Swiper(root, {
    modules: [EffectCoverflow, Keyboard, Mousewheel],
    effect: 'coverflow',
    grabCursor: true,
    centeredSlides: true,
    coverflowEffect: {
      rotate: 0,
      stretch: 0,
      depth: 100,
      modifier: 2.5,
    },
    keyboard: {
      enabled: true,
    },
    mousewheel: {
      thresholdDelta: 70,
    },
    spaceBetween: 30,
    loop: false,
    breakpoints: {
      640: {
        slidesPerView: 2,
      },
      1024: {
        slidesPerView: 3,
      },
    },
    on: {
      slideChange: (swiper) => {
        activeOverviewCard.value = swiper.activeIndex
      },
    },
  })

  const initialIndex = Math.min(1, overviewAttractions.value.length - 1)
  activeOverviewCard.value = initialIndex
  overviewSwiper.slideTo(initialIndex, 0, false)
}

// 知识图谱相关
const graphData = ref<KnowledgeGraphData | null>(null)
const graphCategories = ref<GraphCategory[]>([])
let kgChart: echarts.ECharts | null = null

const ensureMapReady = async () => {
  await nextTick()
  if (!map) {
    await initMap()
    return
  }

  if (typeof map.resize === 'function') {
    map.resize()
  }
}

const ensureGraphReady = async () => {
  if (!graphData.value) return
  await nextTick()
  if (!kgChart) {
    initKnowledgeGraph()
    return
  }
  kgChart.resize()
}

const CATEGORY_KEY_MAP: Record<string, string> = {
  '城市': 'city',
  '都市': 'city',
  'city': 'city',
  '日程': 'schedule',
  '行程': 'schedule',
  'schedule': 'schedule',
  '景点': 'attraction',
  '観光地': 'attraction',
  'attraction': 'attraction',
  '酒店': 'hotel',
  'ホテル': 'hotel',
  'hotel': 'hotel',
  '餐饮': 'meal',
  '食事': 'meal',
  'meal': 'meal',
  '天气': 'weather',
  '天気': 'weather',
  'weather': 'weather',
  '预算': 'budget',
  '予算': 'budget',
  'budget': 'budget',
  '偏好/建议': 'suggestion',
  '好み/提案': 'suggestion',
  'preference/suggestion': 'suggestion',
}

const CATEGORY_COLORS: Record<string, string> = {
  city: '#4A90D9',
  schedule: '#5B8FF9',
  attraction: '#5AD8A6',
  hotel: '#F6BD16',
  meal: '#E8684A',
  weather: '#6DC8EC',
  budget: '#FF9845',
  suggestion: '#B37FEB',
}

const normalizeCategoryKey = (name: string): string => {
  const key = name.toLowerCase()
  return CATEGORY_KEY_MAP[name] || CATEGORY_KEY_MAP[key] || name
}

const getCategoryColor = (name: string): string => {
  const key = normalizeCategoryKey(name)
  return CATEGORY_COLORS[key] || '#999'
}

const getCategoryLabel = (name: string): string => {
  const key = normalizeCategoryKey(name)
  if (key in CATEGORY_COLORS) {
    return t(`result.graph.categories.${key}`)
  }
  return name
}

const quickQuestions = [
  {
    labelKey: 'result.chat.quickPriceLabel',
    questionKey: 'result.chat.quickPriceQuestion',
  },
  {
    labelKey: 'result.chat.quickSuitabilityLabel',
    questionKey: 'result.chat.quickSuitabilityQuestion',
  },
  {
    labelKey: 'result.chat.quickMealLabel',
    questionKey: 'result.chat.quickMealQuestion',
  },
]

// 聊天相关
const chatOpen = ref(false)
const chatInput = ref('')
const chatHistory = ref<ChatMessage[]>([])
const chatLoading = ref(false)
const chatMessagesRef = ref<HTMLElement | null>(null)
const chatSessionId = ref('')

const scrollChatToBottom = () => {
  nextTick(() => {
    if (chatMessagesRef.value) {
      chatMessagesRef.value.scrollTop = chatMessagesRef.value.scrollHeight
    }
  })
}

const sendQuickQuestion = (q: string) => {
  chatInput.value = q
  sendChatMessage()
}

const sendChatMessage = async () => {
  const text = chatInput.value.trim()
  if (!text || chatLoading.value || !tripPlan.value) return

  chatHistory.value.push({ role: 'user', content: text })
  chatInput.value = ''
  chatLoading.value = true
  scrollChatToBottom()

  try {
    const res = await sendChatMessageApi(
      text,
      tripPlan.value,
      chatHistory.value.slice(0, -1), // 排除本次提问
      chatSessionId.value || undefined
    )

    if (res.success) {
      chatHistory.value.push({ role: 'assistant', content: res.reply })
      // 保存 session_id 用于后续对话
      if (res.session_id && !chatSessionId.value) {
        chatSessionId.value = res.session_id
      }
    } else {
      chatHistory.value.push({ role: 'assistant', content: t('result.chat.replyFallback') })
    }
  } catch (err) {
    console.error('Chat error:', err)
    chatHistory.value.push({ role: 'assistant', content: t('result.chat.networkError') })
  } finally {
    chatLoading.value = false
    scrollChatToBottom()
  }
}

// 加载聊天历史
const loadChatHistory = async () => {
  if (!chatSessionId.value) return

  try {
    const res = await getChatHistory(chatSessionId.value)
    if (res.success && res.messages.length > 0) {
      chatHistory.value = res.messages
    }
  } catch (err) {
    console.error('加载聊天历史失败:', err)
  }
}

// 从 URL 加载结果
const loadResultFromUrl = async () => {
  const { query } = route

  // 检查各种 ID 参数
  const taskId = query.task_id as string
  const sessionId = query.session_id as string
  const planId = query.plan_id as string
  const id = query.id as string // 通用 ID 参数

  // 确定 ID 类型
  if (taskId) {
    currentIdType.value = 'task'
    currentId.value = taskId
  } else if (sessionId) {
    currentIdType.value = 'session'
    currentId.value = sessionId
  } else if (planId) {
    currentIdType.value = 'plan'
    currentId.value = planId
  } else if (id) {
    // 通用 id 参数，尝试作为 task_id 处理
    currentIdType.value = 'task'
    currentId.value = id
  } else {
    // 没有 URL 参数，尝试从 sessionStorage 加载（向后兼容）
    return loadFromSessionStorage()
  }

  // 开始加载
  loading.value = true
  loadingMessage.value = t('result.loading.fetching')
  error.value = ''

  try {
    let result: {
      status: string
      result?: TripPlan
      graph_data?: KnowledgeGraphData
      error?: string
    }

    // 根据 ID 类型调用不同 API
    switch (currentIdType.value) {
      case 'task':
        result = await getResultByTaskId(currentId.value)
        break
      case 'session':
        result = await getResultBySessionId(currentId.value)
        chatSessionId.value = currentId.value
        break
      case 'plan':
        result = await getResultByPlanId(currentId.value)
        break
      default:
        throw new Error('Unknown ID type')
    }

    if (result.status === 'completed' && result.result) {
      tripPlan.value = result.result
      if (result.graph_data) {
        graphData.value = result.graph_data
        graphCategories.value = result.graph_data.categories || []
      }

      // 加载景点图片
      await loadAttractionPhotos()

      // 初始化组件
      if (activeSection.value === 'map') await ensureMapReady()
      if (activeSection.value === 'knowledge-graph') await ensureGraphReady()
      if (activeSection.value === 'overview') await initOverviewSwiper()

      // 加载聊天历史
      if (chatSessionId.value) {
        await loadChatHistory()
      }

      message.success(t('result.messages.loadSuccess'))
    } else if (result.status === 'processing') {
      // 任务还在处理中，使用 SSE 订阅进度
      loadingMessage.value = t('result.loading.processing')
      subscribeToProgress(currentId.value)
    } else if (result.status === 'failed') {
      error.value = result.error || t('result.error.loadFailed')
    } else {
      error.value = t('result.error.unknownStatus')
    }
  } catch (err: any) {
    console.error('加载结果失败:', err)
    error.value = err.message || t('result.error.loadFailed')
  } finally {
    if (error.value) {
      loading.value = false
    }
  }
}

// 订阅任务进度（SSE）
const subscribeToProgress = (taskId: string) => {
  sseConnection = subscribeTaskProgress(
    taskId,
    (data) => {
      loadingProgress.value = data.progress || 0
      loadingMessage.value = data.message || t('result.loading.processing')

      if (data.status === 'completed' && data.result) {
        tripPlan.value = data.result
        if (data.graph_data) {
          graphData.value = data.graph_data
          graphCategories.value = data.graph_data.categories || []
        }
        loading.value = false
        loadingProgress.value = 100

        // 加载景点图片和初始化
        loadAttractionPhotos().then(() => {
          if (activeSection.value === 'map') ensureMapReady()
          if (activeSection.value === 'knowledge-graph') ensureGraphReady()
          if (activeSection.value === 'overview') initOverviewSwiper()
        })

        message.success(t('result.messages.loadSuccess'))
      } else if (data.status === 'failed') {
        loading.value = false
        error.value = data.error || t('result.error.processingFailed')
      }
    },
    (err) => {
      console.error('SSE 错误:', err)
      // SSE 失败，切换到轮询作为 fallback
      fallbackToPolling(taskId)
    },
    () => {
      // 完成回调
      console.log('SSE 连接关闭')
    }
  )
}

// 轮询作为 fallback
const fallbackToPolling = async (taskId: string) => {
  loadingMessage.value = t('result.loading.polling')

  const pollInterval = setInterval(async () => {
    try {
      const result = await getResultByTaskId(taskId)

      if (result.status === 'completed' && result.result) {
        clearInterval(pollInterval)
        tripPlan.value = result.result
        if (result.graph_data) {
          graphData.value = result.graph_data
          graphCategories.value = result.graph_data.categories || []
        }
        loading.value = false
        loadingProgress.value = 100

        await loadAttractionPhotos()
        if (activeSection.value === 'map') await ensureMapReady()
        if (activeSection.value === 'knowledge-graph') await ensureGraphReady()
        if (activeSection.value === 'overview') await initOverviewSwiper()

        message.success(t('result.messages.loadSuccess'))
      } else if (result.status === 'failed') {
        clearInterval(pollInterval)
        loading.value = false
        error.value = result.error || t('result.error.processingFailed')
      }
      // processing 状态继续轮询
    } catch (err) {
      clearInterval(pollInterval)
      loading.value = false
      error.value = t('result.error.pollingFailed')
    }
  }, 3000)
}

// 从 sessionStorage 加载（向后兼容）
const loadFromSessionStorage = () => {
  const data = sessionStorage.getItem('tripPlan')
  if (data) {
    try {
      tripPlan.value = JSON.parse(data)
      // 加载景点图片
      loadAttractionPhotos()
      // 加载知识图谱
      const gd = sessionStorage.getItem('graphData')
      if (gd) {
        graphData.value = JSON.parse(gd)
        graphCategories.value = graphData.value?.categories || []
      }
      if (activeSection.value === 'map') ensureMapReady()
      if (activeSection.value === 'knowledge-graph') ensureGraphReady()
      if (activeSection.value === 'overview') initOverviewSwiper()
    } catch (err) {
      console.error('从 sessionStorage 加载失败:', err)
    }
  }
}

// 重试加载
const retryLoad = () => {
  if (currentId.value) {
    loadResultFromUrl()
  } else {
    goBack()
  }
}

onMounted(async () => {
  await loadResultFromUrl()
})

onUnmounted(() => {
  // 清理 SSE 连接
  if (sseConnection) {
    sseConnection.close()
    sseConnection = null
  }
  destroyOverviewSwiper()
  if (kgChart) {
    kgChart.dispose()
    kgChart = null
  }
})

watch(activeSection, async (section) => {
  if (!tripPlan.value) return
  if (section === 'map') await ensureMapReady()
  if (section === 'knowledge-graph') await ensureGraphReady()
  if (section === 'overview') await initOverviewSwiper()
})

watch(
  overviewAttractions,
  (items) => {
    if (items.length === 0) {
      activeOverviewCard.value = -1
      return
    }
    if (activeOverviewCard.value < 0 || activeOverviewCard.value >= items.length) {
      activeOverviewCard.value = Math.min(1, items.length - 1)
    }
    if (activeSection.value === 'overview') {
      void initOverviewSwiper()
    }
  },
  { immediate: true }
)

const goBack = () => {
  router.push('/')
}

// 滚动到指定区域
const scrollToSection = ({ key }: { key: string }) => {
  if (key.startsWith('day-')) {
    const dayIndex = Number(key.replace('day-', ''))
    if (!Number.isNaN(dayIndex)) {
      activeDays.value = [dayIndex]
      activeSection.value = 'days'
      return
    }
  }

  activeSection.value = key
}

const goToDayFromOverview = (dayArrayIndex: number) => {
  activeDays.value = [dayArrayIndex]
  activeSection.value = 'days'
}

const setActiveOverviewCard = (index: number) => {
  activeOverviewCard.value = index
  if (overviewSwiper && overviewSwiper.activeIndex !== index) {
    overviewSwiper.slideTo(index)
  }
}

// 切换编辑模式
const toggleEditMode = () => {
  editMode.value = true
  // 保存原始数据用于取消编辑
  originalPlan.value = JSON.parse(JSON.stringify(tripPlan.value))
  message.info(t('result.messages.enterEditMode'))
}

// 保存修改
const saveChanges = () => {
  editMode.value = false
  // 更新sessionStorage（向后兼容）
  if (tripPlan.value) {
    sessionStorage.setItem('tripPlan', JSON.stringify(tripPlan.value))
  }
  message.success(t('result.messages.changesSaved'))

  // 重新初始化地图以反映更改
  if (map) {
    map.destroy()
    map = null
  }
  if (activeSection.value === 'map') {
    nextTick(() => {
      initMap()
    })
  }
}

// 取消编辑
const cancelEdit = () => {
  if (originalPlan.value) {
    tripPlan.value = JSON.parse(JSON.stringify(originalPlan.value))
  }
  editMode.value = false
  message.info(t('result.messages.editCanceled'))
}

// 删除景点
const deleteAttraction = (dayIndex: number, attrIndex: number) => {
  if (!tripPlan.value) return

  const day = tripPlan.value.days[dayIndex]
  if (day.attractions.length <= 1) {
    message.warning(t('result.messages.keepOneAttraction'))
    return
  }

  day.attractions.splice(attrIndex, 1)
  message.success(t('result.messages.attractionDeleted'))
}

// 移动景点顺序
const moveAttraction = (dayIndex: number, attrIndex: number, direction: 'up' | 'down') => {
  if (!tripPlan.value) return

  const day = tripPlan.value.days[dayIndex]
  const attractions = day.attractions

  if (direction === 'up' && attrIndex > 0) {
    [attractions[attrIndex], attractions[attrIndex - 1]] = [attractions[attrIndex - 1], attractions[attrIndex]]
  } else if (direction === 'down' && attrIndex < attractions.length - 1) {
    [attractions[attrIndex], attractions[attrIndex + 1]] = [attractions[attrIndex + 1], attractions[attrIndex]]
  }
}

const getMealLabel = (type: string): string => {
  const labels: Record<string, string> = {
    breakfast: t('result.meals.breakfast'),
    lunch: t('result.meals.lunch'),
    dinner: t('result.meals.dinner'),
    snack: t('result.meals.snack')
  }
  return labels[type] || type
}

// 加载所有景点图片
const loadAttractionPhotos = async () => {
  if (!tripPlan.value) return

  const promises: Promise<void>[] = []
  const apiBase = import.meta.env.VITE_API_BASE_URL ?? ''

  tripPlan.value.days.forEach(day => {
    day.attractions.forEach(attraction => {
      const promise = fetch(`${apiBase}/api/poi/photo?name=${encodeURIComponent(attraction.name)}`)
        .then(res => res.json())
        .then(data => {
          if (data.success && data.data.photo_url) {
            attractionPhotos.value[attraction.name] = data.data.photo_url
          }
        })
        .catch(err => {
          console.error(`获取${attraction.name}图片失败:`, err)
        })

      promises.push(promise)
    })
  })

  await Promise.all(promises)
}

// 获取景点图片
const getAttractionImage = (name: string, index: number): string => {
  // 如果已加载真实图片,返回真实图片
  if (attractionPhotos.value[name]) {
    return attractionPhotos.value[name]
  }

  // 返回一个纯色占位图(避免跨域问题)
  const colors = [
    { start: '#667eea', end: '#764ba2' },
    { start: '#f093fb', end: '#f5576c' },
    { start: '#4facfe', end: '#00f2fe' },
    { start: '#43e97b', end: '#38f9d7' },
    { start: '#fa709a', end: '#fee140' }
  ]
  const colorIndex = index % colors.length
  const { start, end } = colors[colorIndex]

  // 使用base64编码避免中文问题
  const svg = `<svg xmlns="http://www.w3.org/2000/svg" width="400" height="300">
    <defs>
      <linearGradient id="grad${index}" x1="0%" y1="0%" x2="100%" y2="100%">
        <stop offset="0%" style="stop-color:${start};stop-opacity:1" />
        <stop offset="100%" style="stop-color:${end};stop-opacity:1" />
      </linearGradient>
    </defs>
    <rect width="400" height="300" fill="url(#grad${index})"/>
    <text x="50%" y="50%" dominant-baseline="middle" text-anchor="middle" font-family="sans-serif" font-size="24" font-weight="bold" fill="white">${name}</text>
  </svg>`

  return `data:image/svg+xml;base64,${btoa(unescape(encodeURIComponent(svg)))}`
}

// 图片加载失败时的处理
const handleImageError = (event: Event) => {
  const img = event.target as HTMLImageElement
  // 使用灰色占位图
  const label = encodeURIComponent(t('result.imageLoadFailed'))
  img.src = `data:image/svg+xml,%3Csvg xmlns="http://www.w3.org/2000/svg" width="400" height="300"%3E%3Crect width="400" height="300" fill="%23f0f0f0"/%3E%3Ctext x="50%25" y="50%25" dominant-baseline="middle" text-anchor="middle" font-family="sans-serif" font-size="18" fill="%23999"%3E${label}%3C/text%3E%3C/svg%3E`
}



// ========== 构建导出用的纯净 HTML ==========
const buildExportHTML = (): string => {
  if (!tripPlan.value) return ''
  const tp = tripPlan.value as TripPlan & {
    hotel_recommendations?: Array<{
      name?: string
      price?: number | string
      address?: string
    }>
  }

  const mealLabels: Record<string, string> = {
    breakfast: t('result.meals.breakfast'),
    lunch: t('result.meals.lunch'),
    dinner: t('result.meals.dinner'),
    snack: t('result.meals.snack'),
  }

  // 每日行程 HTML
  let daysHTML = ''
  tp.days.forEach((day) => {
    let attractionsHTML = ''
    day.attractions.forEach((a, ai) => {
      const photoUrl = attractionPhotos.value[a.name] || ''
      const durationText = t('result.export.durationLine', { duration: a.visit_duration || '—' })
      const imgTag = photoUrl
        ? `<img src="${photoUrl}" style="width:100%;height:160px;object-fit:cover;border-radius:8px;margin-bottom:8px;" crossorigin="anonymous" />`
        : `<div style="width:100%;height:80px;background:linear-gradient(135deg,#667eea,#764ba2);border-radius:8px;margin-bottom:8px;display:flex;align-items:center;justify-content:center;color:#fff;font-size:18px;font-weight:bold;">${a.name}</div>`
      attractionsHTML += `
        <div style="flex:0 0 48%;background:#fff;border-radius:10px;padding:14px;box-shadow:0 2px 8px rgba(0,0,0,0.07);margin-bottom:14px;">
          ${imgTag}
          <h4 style="margin:0 0 6px;font-size:15px;color:#1a1a1a;">${ai + 1}. ${a.name}</h4>
          <p style="margin:2px 0;font-size:12px;color:#555;">${a.address || '—'}</p>
          <p style="margin:2px 0;font-size:12px;color:#555;">${durationText}${a.ticket_price ? `  |  ¥${a.ticket_price}` : ''}</p>
          <p style="margin:4px 0;font-size:12px;color:#666;">${a.description || ''}</p>
        </div>`
    })

    // 餐饮推荐
    let mealsHTML = ''
    if (day.meals && day.meals.length) {
      mealsHTML = `<div style="margin-top:10px;"><strong style="color:#333;">${t('result.export.mealTitle')}</strong><div style="display:flex;flex-wrap:wrap;gap:10px;margin-top:6px;">`
      day.meals.forEach(m => {
        mealsHTML += `<div style="background:#fffbe6;padding:8px 14px;border-radius:8px;font-size:12px;color:#333;"><b>${mealLabels[m.type] || m.type}</b>: ${m.name || t('result.export.noMealRecommendation')}${m.estimated_cost ? ` (¥${m.estimated_cost})` : ''}</div>`
      })
      mealsHTML += '</div></div>'
    }

    daysHTML += `
      <div style="background:#ffffff;border-radius:14px;padding:20px;margin-bottom:18px;box-shadow:0 2px 10px rgba(0,0,0,0.06);">
        <h3 style="margin:0 0 14px;color:#667eea;font-size:18px;">${t('result.export.dayTitle', { day: day.day_index + 1 })} <span style="font-size:14px;color:#888;margin-left:8px;">${day.date || ''}</span></h3>
        <div style="display:flex;flex-wrap:wrap;gap:12px;">
          ${attractionsHTML}
        </div>
        ${mealsHTML}
      </div>`
  })

  // 预算 HTML
  let budgetHTML = ''
  if (tp.budget) {
    const b = tp.budget
    budgetHTML = `
      <div style="background:#ffffff;border-radius:14px;padding:20px;margin-bottom:18px;box-shadow:0 2px 10px rgba(0,0,0,0.06);">
        <h3 style="margin:0 0 14px;color:#667eea;">${t('result.budget.title')}</h3>
        <div style="display:flex;flex-wrap:wrap;gap:10px;margin-bottom:14px;">
          <div style="flex:1;min-width:120px;background:#f5f7fa;padding:14px;border-radius:10px;text-align:center;">
            <div style="font-size:12px;color:#888;">${t('result.budget.attraction')}</div><div style="font-size:20px;font-weight:bold;color:#333;">¥${b.total_attractions || 0}</div>
          </div>
          <div style="flex:1;min-width:120px;background:#f5f7fa;padding:14px;border-radius:10px;text-align:center;">
            <div style="font-size:12px;color:#888;">${t('result.budget.hotel')}</div><div style="font-size:20px;font-weight:bold;color:#333;">¥${b.total_hotels || 0}</div>
          </div>
          <div style="flex:1;min-width:120px;background:#f5f7fa;padding:14px;border-radius:10px;text-align:center;">
            <div style="font-size:12px;color:#888;">${t('result.budget.meal')}</div><div style="font-size:20px;font-weight:bold;color:#333;">¥${b.total_meals || 0}</div>
          </div>
          <div style="flex:1;min-width:120px;background:#f5f7fa;padding:14px;border-radius:10px;text-align:center;">
            <div style="font-size:12px;color:#888;">${t('result.budget.transport')}</div><div style="font-size:20px;font-weight:bold;color:#333;">¥${b.total_transportation || 0}</div>
          </div>
        </div>
        <div style="background:linear-gradient(135deg,#667eea,#764ba2);color:#fff;padding:16px 20px;border-radius:12px;display:flex;justify-content:space-between;align-items:center;">
          <span style="font-size:16px;">${t('result.budget.total')}</span>
          <span style="font-size:26px;font-weight:bold;">¥${b.total || 0}</span>
        </div>
      </div>`
  }

  // 天气 HTML
  let weatherHTML = ''
  if (tp.weather_info) {
    if (Array.isArray(tp.weather_info) && tp.weather_info.length > 0) {
      let weatherCards = ''
      tp.weather_info.forEach((w: any) => {
        weatherCards += `
          <div style="flex:1;min-width:180px;background:#2b2d3c;padding:16px;border-radius:12px;margin:5px;">
            <div style="text-align:center;color:#00e5ff;font-weight:bold;margin-bottom:12px;font-size:15px;">${w.date}</div>
            <div style="display:flex;align-items:center;margin-bottom:10px;">
              <div style="line-height:1.2;">
                <div style="font-size:12px;color:#99b0c9;margin-bottom:2px;">${t('result.export.daytime')}</div>
                <div style="font-size:14px;color:#fff;font-weight:600;">${w.day_weather} ${w.day_temp}°C</div>
              </div>
            </div>
            <div style="display:flex;align-items:center;margin-bottom:12px;">
              <div style="line-height:1.2;">
                <div style="font-size:12px;color:#99b0c9;margin-bottom:2px;">${t('result.export.nighttime')}</div>
                <div style="font-size:14px;color:#fff;font-weight:600;">${w.night_weather} ${w.night_temp}°C</div>
              </div>
            </div>
            <div style="border-top:1px solid rgba(255,255,255,0.1);padding-top:10px;text-align:center;font-size:12px;color:#99b0c9;">
              ${w.wind_direction} ${w.wind_power}
            </div>
          </div>`
      })
      weatherHTML = `
        <div style="background:#ffffff;border-radius:14px;padding:20px;margin-bottom:18px;box-shadow:0 2px 10px rgba(0,0,0,0.06);">
          <h3 style="margin:0 0 14px;color:#667eea;">${t('result.export.weatherTitle')}</h3>
          <div style="display:flex;flex-wrap:wrap;gap:10px;">
            ${weatherCards}
          </div>
        </div>`
    } else {
      weatherHTML = `
        <div style="background:#ffffff;border-radius:14px;padding:20px;margin-bottom:18px;box-shadow:0 2px 10px rgba(0,0,0,0.06);">
          <h3 style="margin:0 0 10px;color:#667eea;">${t('result.export.weatherTitle')}</h3>
          <p style="font-size:14px;color:#333;line-height:1.8;">${typeof tp.weather_info === 'string' ? tp.weather_info : JSON.stringify(tp.weather_info)}</p>
        </div>`
    }
  }

  // 酒店 HTML
  let hotelHTML = ''
  if (tp.hotel_recommendations && tp.hotel_recommendations.length) {
    let hotelItems = ''
    tp.hotel_recommendations.forEach((h) => {
      hotelItems += `<div style="background:#e3f2fd;padding:12px 16px;border-radius:10px;margin-bottom:8px;">
        <b style="color:#1565c0;">${h.name || t('result.export.hotelFallback')}</b>
        ${h.price ? `<span style="float:right;color:#e65100;font-weight:bold;">¥${h.price}${t('result.export.perNight')}</span>` : ''}
        ${h.address ? `<p style="margin:4px 0 0;font-size:12px;color:#555;">${h.address}</p>` : ''}
      </div>`
    })
    hotelHTML = `
      <div style="background:#ffffff;border-radius:14px;padding:20px;margin-bottom:18px;box-shadow:0 2px 10px rgba(0,0,0,0.06);">
        <h3 style="margin:0 0 14px;color:#1976d2;">${t('result.hotelTitle')}</h3>
        ${hotelItems}
      </div>`
  }

  return `
    <div style="width:800px;padding:30px;background:#f0f2f5;font-family:'Segoe UI','PingFang SC','Microsoft YaHei',sans-serif;color:#333;">
      <div style="text-align:center;margin-bottom:24px;">
        <h1 style="margin:0;font-size:28px;color:#333;">${t('result.export.title', { city: tp.city })}</h1>
        <p style="margin:6px 0 0;font-size:14px;color:#888;">${t('result.export.subtitle', {
          start: tp.start_date || '',
          end: tp.end_date || '',
          days: tp.days?.length || 0,
        })}</p>
        ${tp.overall_suggestions ? `<p style="margin:8px auto 0;max-width:600px;font-size:13px;color:#666;line-height:1.6;">${tp.overall_suggestions}</p>` : ''}
      </div>
      ${budgetHTML}
      ${daysHTML}
      ${hotelHTML}
      ${weatherHTML}
      <div style="text-align:center;padding:16px;color:#aaa;font-size:12px;">${t('result.export.footer')}</div>
    </div>`
}

// 导出为图片
const exportAsImage = async () => {
  try {
    message.loading({ content: t('result.messages.generatingImage'), key: 'export', duration: 0 })

    const exportContainer = document.createElement('div')
    exportContainer.innerHTML = buildExportHTML()
    exportContainer.style.position = 'absolute'
    exportContainer.style.left = '-9999px'
    document.body.appendChild(exportContainer)

    const canvas = await html2canvas(exportContainer, {
      backgroundColor: '#f0f2f5',
      scale: 2,
      logging: false,
      useCORS: true,
      allowTaint: true
    })

    document.body.removeChild(exportContainer)

    const link = document.createElement('a')
    link.download = `${t('result.export.filePrefix')}_${tripPlan.value?.city}_${new Date().getTime()}.png`
    link.href = canvas.toDataURL('image/png')
    link.click()

    message.success({ content: t('result.messages.imageSuccess'), key: 'export' })
  } catch (error: any) {
    console.error('导出图片失败:', error)
    message.error({ content: t('result.messages.imageFailed', { error: error.message }), key: 'export' })
  }
}

// 导出为PDF
const exportAsPDF = async () => {
  try {
    message.loading({ content: t('result.messages.generatingPdf'), key: 'export', duration: 0 })

    const exportContainer = document.createElement('div')
    exportContainer.innerHTML = buildExportHTML()
    exportContainer.style.position = 'absolute'
    exportContainer.style.left = '-9999px'
    document.body.appendChild(exportContainer)

    const canvas = await html2canvas(exportContainer, {
      backgroundColor: '#f0f2f5',
      scale: 2,
      logging: false,
      useCORS: true,
      allowTaint: true
    })

    document.body.removeChild(exportContainer)

    const imgData = canvas.toDataURL('image/png')
    const pdf = new jsPDF({
      orientation: 'portrait',
      unit: 'mm',
      format: 'a4'
    })

    const imgWidth = 210
    const imgHeight = (canvas.height * imgWidth) / canvas.width

    let heightLeft = imgHeight
    let position = 0

    pdf.addImage(imgData, 'PNG', 0, position, imgWidth, imgHeight)
    heightLeft -= 297

    while (heightLeft > 0) {
      position = heightLeft - imgHeight
      pdf.addPage()
      pdf.addImage(imgData, 'PNG', 0, position, imgWidth, imgHeight)
      heightLeft -= 297
    }

    pdf.save(`${t('result.export.filePrefix')}_${tripPlan.value?.city}_${new Date().getTime()}.pdf`)

    message.success({ content: t('result.messages.pdfSuccess'), key: 'export' })
  } catch (error: any) {
    console.error('导出PDF失败:', error)
    message.error({ content: t('result.messages.pdfFailed', { error: error.message }), key: 'export' })
  }
}
// ========== 知识图谱初始化 ==========
const initKnowledgeGraph = () => {
  if (!graphData.value) return

  const container = document.getElementById('kg-chart-container')
  if (!container) return

  // 如果已存在实例则销毁
  if (kgChart) {
    kgChart.dispose()
  }

  kgChart = echarts.init(container, 'dark')

  const option: echarts.EChartsOption = {
    backgroundColor: 'transparent',
    tooltip: {
      trigger: 'item',
      backgroundColor: 'rgba(12, 23, 32, 0.94)',
      borderColor: 'rgba(215, 110, 66, 0.35)',
      borderWidth: 1,
      padding: [12, 16],
      textStyle: { color: '#fff', fontSize: 13 },
      formatter: (params: any) => {
        if (params.dataType === 'node') {
          const catName = graphData.value?.categories[params.data.category]?.name || ''
          const cat = getCategoryLabel(catName)
          let tip = `<b style="color:#ffe3d6;font-size:15px">${params.data.name}</b><br/>`
          tip += `<span style="color:#aaa">${t('result.graph.type')}:</span>${cat}<br/>`
          if (params.data.value) {
            tip += `<span style="color:#aaa">${t('result.graph.detail')}:</span>${params.data.value}`
          }
          return tip
        }
        if (params.dataType === 'edge') {
          return `<span style="color:#ffe3d6">${params.data.label || t('result.graph.relation')}</span>`
        }
        return ''
      }
    },
    legend: {
      show: false  // 使用自定义legend
    },
    animationDuration: 1500,
    animationEasingUpdate: 'quinticInOut',
    series: [
      {
        type: 'graph',
        layout: 'force',
        data: graphData.value.nodes.map(node => ({
          ...node,
          label: {
            show: node.symbolSize >= 35,
            position: 'inside' as const,
            fontSize: node.symbolSize >= 70 ? 14 : node.symbolSize >= 45 ? 12 : 10,
            color: '#fff',
            fontWeight: 'bold' as const,
            formatter: (params: any) => {
              const name = params.data.name as string
              return name.length > 6 ? name.slice(0, 6) + '…' : name
            },
          },
        })),
        links: graphData.value.edges.map(edge => ({
          ...edge,
          lineStyle: {
            color: 'rgba(255, 255, 255, 0.15)',
            width: 1.5,
            curveness: 0.1,
          },
          label: {
            show: true,
            formatter: edge.label || '',
            fontSize: 10,
            color: 'rgba(255, 255, 255, 0.45)',
          },
        })),
        categories: graphData.value.categories,
        roam: true,
        draggable: true,
        force: {
          repulsion: 350,
          gravity: 0.08,
          edgeLength: [80, 200],
          friction: 0.6,
        },
        emphasis: {
          focus: 'adjacency',
          lineStyle: { width: 4, color: '#d76e42' },
          itemStyle: { borderColor: '#d76e42', borderWidth: 3 },
        },
        edgeSymbol: ['none', 'arrow'],
        edgeSymbolSize: [0, 8],
      },
    ],
  }

  kgChart.setOption(option)

  // 响应窗口变化
  window.addEventListener('resize', () => {
    kgChart?.resize()
  })
}

// 初始化地图
const initMap = async () => {
  try {
    const AMap = await AMapLoader.load({
      key: import.meta.env.VITE_AMAP_WEB_JS_KEY,  // 高德地图Web端(JS API) Key
      version: '2.0',
      plugins: ['AMap.Marker', 'AMap.Polyline', 'AMap.InfoWindow']
    })

    // 创建地图实例
    map = new AMap.Map('amap-container', {
      zoom: 12,
      center: [116.397128, 39.916527], // 默认中心点(北京)
      viewMode: '3D'
    })

    // 添加景点标记
    addAttractionMarkers(AMap)

    message.success(t('result.messages.mapLoaded'))
  } catch (error) {
    console.error('地图加载失败:', error)
    message.error(t('result.messages.mapLoadFailed'))
  }
}

// 添加景点标记
const addAttractionMarkers = (AMap: any) => {
  if (!tripPlan.value) return

  const markers: any[] = []
  const allAttractions: any[] = []

  // 收集所有景点（保留全局编号）
  let globalIndex = 0
  tripPlan.value.days.forEach((day, dayIndex) => {
    day.attractions.forEach((attraction, attrIndex) => {
      globalIndex++
      if (attraction.location && attraction.location.longitude && attraction.location.latitude) {
        allAttractions.push({
          ...attraction,
          dayIndex,
          attrIndex,
          globalIndex   // 全局编号（从1开始）
        })
      }
    })
  })

  // 创建标记
  allAttractions.forEach((attraction, index) => {
    const marker = new AMap.Marker({
      position: [attraction.location.longitude, attraction.location.latitude],
      title: attraction.name,
      label: {
        content: `<div style="background: #4CAF50; color: white; padding: 4px 8px; border-radius: 4px; font-size: 12px;">${index + 1}</div>`,
        offset: new AMap.Pixel(0, -30)
      }
    })

    // 创建信息窗口
    const infoWindow = new AMap.InfoWindow({
      content: `
        <div style="padding: 10px; color: #333;">
          <h4 style="margin: 0 0 8px 0; color: #1a1a1a;">${attraction.name}</h4>
          <p style="margin: 4px 0;"><strong>${t('result.fieldAddress')}:</strong> ${attraction.address}</p>
          <p style="margin: 4px 0;"><strong>${t('result.fieldVisitDuration')}:</strong> ${attraction.visit_duration}${t('result.minuteUnit')}</p>
          <p style="margin: 4px 0;"><strong>${t('result.fieldDescription')}:</strong> ${attraction.description}</p>
          <p style="margin: 4px 0; color: #1890ff;"><strong>${t('result.mapInfo.dayAttraction', { day: attraction.dayIndex + 1, index: attraction.attrIndex + 1 })}</strong></p>
        </div>
      `,
      offset: new AMap.Pixel(0, -30)
    })

    // 点击标记显示信息窗口
    marker.on('click', () => {
      infoWindow.open(map, marker.getPosition())
    })

    markers.push(marker)
  })

  // 添加标记到地图
  map.add(markers)

  // 自动调整视野以包含所有标记
  if (allAttractions.length > 0) {
    map.setFitView(markers)
  }

  // 绘制路线
  drawRoutes(AMap, allAttractions)
}

// 绘制路线
const drawRoutes = (AMap: any, attractions: any[]) => {
  if (attractions.length < 2) return

  // 按天分组绘制路线
  const dayGroups: any = {}
  attractions.forEach(attr => {
    if (!dayGroups[attr.dayIndex]) {
      dayGroups[attr.dayIndex] = []
    }
    dayGroups[attr.dayIndex].push(attr)
  })

  // 为每天的景点绘制路线
  Object.values(dayGroups).forEach((dayAttractions: any) => {
    if (dayAttractions.length < 2) return

    const path = dayAttractions.map((attr: any) => [
      attr.location.longitude,
      attr.location.latitude
    ])

    const polyline = new AMap.Polyline({
      path: path,
      strokeColor: '#1890ff',
      strokeWeight: 4,
      strokeOpacity: 0.8,
      strokeStyle: 'solid',
      showDir: true // 显示方向箭头
    })

    map.add(polyline)
  })
}
</script>

<style scoped>
@import 'swiper/css';

/* ===== Landing 同款视觉基底 - 结果页 ===== */

.result-container {
  min-height: 100vh;
  background: linear-gradient(180deg, #0d171d 0%, #142430 58%, #0f1a22 100%);
  color: #ecf3fa;
  position: relative;
  isolation: isolate;
  overflow-x: hidden;
}

.lower-shade {
  position: fixed;
  inset: 0% 0 -1px 0;
  z-index: 0;
  pointer-events: none;
  background: rgba(6, 14, 20, 0.72);
}

.lower-shade::before {
  content: '';
  position: absolute;
  left: 0;
  right: 0;
  top: -28px;
  height: 28px;
  background: linear-gradient(to bottom, rgba(6, 14, 20, 0), rgba(6, 14, 20, 0.92));
}

.result-main {
  position: relative;
  z-index: 2;
  padding: 70px 20px 44px;
}

.content-wrapper {
  max-width: 1400px;
  margin: 0 auto;
  display: block;
  border: 1.2px solid rgba(236, 243, 250, 0.2);
  border-radius: 16px;
  padding: 20px;
  background: rgba(6, 14, 20, 0.45);
  backdrop-filter: blur(8px);
}

/* 顶部切换导航 */
.top-switch-nav {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 16px;
  margin-bottom: 16px;
  flex-wrap: wrap;
}

.top-switch-menu-wrap {
  flex: 1;
  min-width: 0;
}

.top-switch-menu {
  background: transparent;
  border-bottom: 1px solid rgba(236, 243, 250, 0.15);
}

.top-switch-menu :deep(.ant-menu-item) {
  color: rgba(236, 243, 250, 0.75);
  font-weight: 500;
  transition: color 0.2s ease;
}

.top-switch-menu :deep(.ant-menu-item:hover) {
  color: #fff;
}

.top-switch-menu :deep(.ant-menu-item-selected) {
  color: #fff;
  border-bottom: 2px solid #d76e42;
}

.top-switch-actions {
  display: flex;
  align-items: center;
  gap: 12px;
}

/* 主内容区 */
.main-content {
  display: flex;
  flex-direction: column;
  gap: 16px;
}

/* 概览卡片 */
.overview-card {
  background: rgba(6, 14, 20, 0.55);
  border: 1px solid rgba(236, 243, 250, 0.12);
  border-radius: 12px;
}

.overview-card :deep(.ant-card-head) {
  border-bottom: 1px solid rgba(236, 243, 250, 0.1);
  color: #fff;
}

.overview-card :deep(.ant-card-head-title) {
  font-size: 18px;
  font-weight: 600;
}

.overview-meta {
  display: flex;
  flex-direction: column;
  gap: 8px;
  margin-bottom: 20px;
}

.overview-meta-item {
  color: rgba(236, 243, 250, 0.75);
  font-size: 14px;
}

/* Swiper 样式 */
.overview-swiper {
  padding: 20px 0;
}

.swiper {
  width: 100%;
  padding: 20px 0;
}

/* 顶部信息区 */
.top-info-section {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 16px;
}

.left-info,
.right-map {
  min-height: 400px;
}

.budget-card,
.map-card {
  background: rgba(6, 14, 20, 0.55);
  border: 1px solid rgba(236, 243, 250, 0.12);
  border-radius: 12px;
  height: 100%;
}

.budget-card :deep(.ant-card-head),
.map-card :deep(.ant-card-head) {
  border-bottom: 1px solid rgba(236, 243, 250, 0.1);
  color: #fff;
}

.budget-grid {
  display: grid;
  grid-template-columns: repeat(2, 1fr);
  gap: 16px;
  margin-bottom: 20px;
}

.budget-item {
  background: rgba(236, 243, 250, 0.05);
  padding: 16px;
  border-radius: 8px;
  text-align: center;
}

.budget-label {
  color: rgba(236, 243, 250, 0.6);
  font-size: 12px;
  margin-bottom: 8px;
}

.budget-value {
  color: #fff;
  font-size: 20px;
  font-weight: 600;
}

.budget-total {
  display: flex;
  justify-content: space-between;
  align-items: center;
  padding-top: 16px;
  border-top: 1px solid rgba(236, 243, 250, 0.1);
}

.total-label {
  color: rgba(236, 243, 250, 0.75);
  font-size: 14px;
}

.total-value {
  color: #d76e42;
  font-size: 24px;
  font-weight: 700;
}

/* 知识图谱 */
.kg-card {
  background: rgba(6, 14, 20, 0.55);
  border: 1px solid rgba(236, 243, 250, 0.12);
  border-radius: 12px;
}

.kg-card :deep(.ant-card-head) {
  border-bottom: 1px solid rgba(236, 243, 250, 0.1);
  color: #fff;
}

.kg-legend {
  display: flex;
  flex-wrap: wrap;
  gap: 16px;
  margin-top: 16px;
  padding-top: 16px;
  border-top: 1px solid rgba(236, 243, 250, 0.1);
}

.kg-legend-item {
  display: flex;
  align-items: center;
  gap: 8px;
  color: rgba(236, 243, 250, 0.75);
  font-size: 13px;
}

.kg-legend-dot {
  width: 12px;
  height: 12px;
  border-radius: 50%;
}

/* 每日行程 */
.days-card {
  background: rgba(6, 14, 20, 0.55);
  border: 1px solid rgba(236, 243, 250, 0.12);
  border-radius: 12px;
}

.days-card :deep(.ant-card-head) {
  border-bottom: 1px solid rgba(236, 243, 250, 0.1);
  color: #fff;
}

.days-card :deep(.ant-collapse) {
  background: transparent;
}

.days-card :deep(.ant-collapse-item) {
  border-bottom: 1px solid rgba(236, 243, 250, 0.1);
}

.day-header {
  display: flex;
  align-items: center;
  gap: 12px;
}

.day-title {
  color: #fff;
  font-weight: 600;
}

.day-date {
  color: rgba(236, 243, 250, 0.6);
  font-size: 13px;
}

.day-info {
  display: flex;
  flex-direction: column;
  gap: 12px;
  margin-bottom: 16px;
  padding: 16px;
  background: rgba(236, 243, 250, 0.05);
  border-radius: 8px;
}

.info-row {
  display: flex;
  gap: 8px;
}

.info-row .label {
  color: rgba(236, 243, 250, 0.6);
  min-width: 80px;
}

.info-row .value {
  color: #fff;
  flex: 1;
}

/* 景点卡片 */
.attraction-card {
  background: rgba(6, 14, 20, 0.4);
  border: 1px solid rgba(236, 243, 250, 0.1);
}

.attraction-card :deep(.ant-card-head) {
  background: transparent;
  border-bottom: 1px solid rgba(236, 243, 250, 0.1);
}

.attraction-card :deep(.ant-card-head-title) {
  color: #fff;
  font-size: 14px;
}

.attraction-image-wrapper {
  position: relative;
  margin-bottom: 12px;
}

.attraction-image {
  width: 100%;
  height: 160px;
  object-fit: cover;
  border-radius: 8px;
}

.attraction-badge {
  position: absolute;
  top: 8px;
  left: 8px;
  width: 28px;
  height: 28px;
  background: #d76e42;
  border-radius: 50%;
  display: flex;
  align-items: center;
  justify-content: center;
}

.badge-number {
  color: #fff;
  font-weight: 600;
  font-size: 14px;
}

.price-tag {
  position: absolute;
  bottom: 8px;
  right: 8px;
  background: rgba(0, 0, 0, 0.7);
  color: #fff;
  padding: 4px 8px;
  border-radius: 4px;
  font-size: 12px;
  font-weight: 500;
}

/* 酒店卡片 */
.hotel-card {
  background: rgba(6, 14, 20, 0.4);
  border: 1px solid rgba(236, 243, 250, 0.1);
  margin-top: 16px;
}

.hotel-card :deep(.ant-card-head) {
  background: transparent;
  border-bottom: 1px solid rgba(236, 243, 250, 0.1);
}

.hotel-title {
  color: #fff;
}

/* 天气卡片 */
.weather-card {
  background: rgba(6, 14, 20, 0.4);
  border: 1px solid rgba(236, 243, 250, 0.1);
  text-align: center;
}

.weather-date {
  color: #fff;
  font-weight: 600;
  margin-bottom: 12px;
}

.weather-info-row {
  margin-bottom: 8px;
}

.weather-label {
  color: rgba(236, 243, 250, 0.6);
  font-size: 12px;
}

.weather-value {
  color: #fff;
  font-size: 14px;
}

.weather-wind {
  color: rgba(236, 243, 250, 0.6);
  font-size: 12px;
  margin-top: 8px;
  padding-top: 8px;
  border-top: 1px solid rgba(236, 243, 250, 0.1);
}

/* 空状态 */
.empty-state-panel,
.loading-state-panel,
.error-state-panel {
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  min-height: 60vh;
  padding: 40px;
}

.loading-progress {
  width: 100%;
  max-width: 400px;
  margin-top: 24px;
}

.empty-desc {
  color: rgba(236, 243, 250, 0.6);
}

.empty-back-btn {
  margin-top: 16px;
}

/* 回到顶部 */
.back-top-button {
  background: #d76e42;
  color: #fff;
  padding: 8px 16px;
  border-radius: 4px;
  font-size: 13px;
  font-weight: 500;
}

/* AI 聊天窗口 */
.chat-toggle-btn {
  position: fixed;
  right: 24px;
  bottom: 24px;
  background: #d76e42;
  color: #fff;
  padding: 12px 24px;
  border-radius: 24px;
  cursor: pointer;
  font-weight: 500;
  box-shadow: 0 4px 12px rgba(215, 110, 66, 0.4);
  transition: all 0.3s ease;
  z-index: 100;
}

.chat-toggle-btn:hover,
.chat-toggle-btn.active {
  background: #e8855a;
  transform: translateY(-2px);
}

.chat-panel {
  position: fixed;
  right: 24px;
  bottom: 80px;
  width: 380px;
  height: 500px;
  background: rgba(6, 14, 20, 0.95);
  border: 1px solid rgba(236, 243, 250, 0.15);
  border-radius: 16px;
  display: flex;
  flex-direction: column;
  z-index: 99;
  backdrop-filter: blur(12px);
  box-shadow: 0 8px 32px rgba(0, 0, 0, 0.4);
}

.chat-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  padding: 16px 20px;
  border-bottom: 1px solid rgba(236, 243, 250, 0.1);
  color: #fff;
  font-weight: 600;
}

.chat-close {
  background: transparent;
  border: none;
  color: rgba(236, 243, 250, 0.6);
  cursor: pointer;
  font-size: 13px;
}

.chat-close:hover {
  color: #fff;
}

.chat-messages {
  flex: 1;
  overflow-y: auto;
  padding: 16px 20px;
}

.chat-empty {
  text-align: center;
  color: rgba(236, 243, 250, 0.6);
  padding: 40px 20px;
}

.chat-suggestions {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
  margin-top: 16px;
  justify-content: center;
}

.chat-suggestion {
  background: rgba(215, 110, 66, 0.2);
  color: #d76e42;
  padding: 6px 12px;
  border-radius: 16px;
  font-size: 12px;
  cursor: pointer;
  transition: all 0.2s ease;
}

.chat-suggestion:hover {
  background: rgba(215, 110, 66, 0.3);
}

.chat-bubble {
  margin-bottom: 12px;
  display: flex;
}

.chat-bubble.user {
  justify-content: flex-end;
}

.chat-bubble.assistant {
  justify-content: flex-start;
}

.bubble-content {
  max-width: 80%;
  padding: 12px 16px;
  border-radius: 12px;
  font-size: 14px;
  line-height: 1.5;
}

.chat-bubble.user .bubble-content {
  background: #d76e42;
  color: #fff;
  border-bottom-right-radius: 4px;
}

.chat-bubble.assistant .bubble-content {
  background: rgba(236, 243, 250, 0.1);
  color: #fff;
  border-bottom-left-radius: 4px;
}

.bubble-content.typing {
  display: flex;
  gap: 4px;
  padding: 16px;
}

.dot {
  width: 8px;
  height: 8px;
  background: rgba(236, 243, 250, 0.6);
  border-radius: 50%;
  animation: bounce 1.4s infinite ease-in-out both;
}

.dot:nth-child(1) { animation-delay: -0.32s; }
.dot:nth-child(2) { animation-delay: -0.16s; }

@keyframes bounce {
  0%, 80%, 100% { transform: scale(0); }
  40% { transform: scale(1); }
}

.chat-input-area {
  display: flex;
  gap: 8px;
  padding: 12px 16px;
  border-top: 1px solid rgba(236, 243, 250, 0.1);
}

.chat-input {
  flex: 1;
  background: rgba(236, 243, 250, 0.1);
  border: 1px solid rgba(236, 243, 250, 0.15);
  border-radius: 20px;
  padding: 10px 16px;
  color: #fff;
  font-size: 14px;
  outline: none;
}

.chat-input::placeholder {
  color: rgba(236, 243, 250, 0.4);
}

.chat-input:focus {
  border-color: #d76e42;
}

.chat-send-btn {
  background: #d76e42;
  color: #fff;
  border: none;
  padding: 10px 20px;
  border-radius: 20px;
  font-weight: 500;
  cursor: pointer;
  transition: all 0.2s ease;
}

.chat-send-btn:hover:not(:disabled) {
  background: #e8855a;
}

.chat-send-btn:disabled {
  opacity: 0.5;
  cursor: not-allowed;
}

/* 动画 */
.chat-slide-enter-active,
.chat-slide-leave-active {
  transition: all 0.3s ease;
}

.chat-slide-enter-from,
.chat-slide-leave-to {
  opacity: 0;
  transform: translateY(20px);
}

/* 响应式 */
@media (max-width: 768px) {
  .top-switch-nav {
    flex-direction: column;
    align-items: stretch;
  }

  .top-switch-actions {
    justify-content: flex-end;
  }

  .top-info-section {
    grid-template-columns: 1fr;
  }

  .chat-panel {
    right: 16px;
    left: 16px;
    width: auto;
  }

  .chat-toggle-btn {
    right: 16px;
    bottom: 16px;
  }
}
</style>
