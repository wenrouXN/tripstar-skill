import axios from 'axios'
import type { TripFormData, TripPlanResponse, TripPlan, KnowledgeGraphData, ChatMessage } from '@/types'
import { i18n } from '@/i18n'

const API_BASE_URL = import.meta.env.VITE_API_BASE_URL ?? 'http://localhost:8000'
const t = i18n.global.t

const apiClient = axios.create({
  baseURL: API_BASE_URL,
  timeout: 0, // 无超时限制，等待后端返回结果
  headers: {
    'Content-Type': 'application/json'
  }
})

// 请求拦截器
apiClient.interceptors.request.use(
  (config) => {
    console.log('发送请求:', config.method?.toUpperCase(), config.url)
    return config
  },
  (error) => {
    console.error('请求错误:', error)
    return Promise.reject(error)
  }
)

// 响应拦截器
apiClient.interceptors.response.use(
  (response) => {
    console.log('收到响应:', response.status, response.config.url)
    return response
  },
  (error) => {
    console.error('响应错误:', error.response?.status, error.message)
    return Promise.reject(error)
  }
)

/**
 * 提交旅行规划任务（立即返回 task_id）
 */
export async function submitTripPlan(formData: TripFormData): Promise<{ task_id: string }> {
  try {
    const response = await apiClient.post('/api/trip/plan', formData)
    return response.data
  } catch (error: any) {
    console.error('提交旅行计划失败:', error)
    throw new Error(error.response?.data?.detail || error.message || t('api.submitTripPlanFailed'))
  }
}

/**
 * 轮询任务状态
 */
export async function pollTaskStatus(taskId: string): Promise<any> {
  try {
    const response = await apiClient.get(`/api/trip/status/${taskId}`)
    return response.data
  } catch (error: any) {
    console.error('查询任务状态失败:', error)
    throw new Error(error.response?.data?.detail || error.message || t('api.queryTaskStatusFailed'))
  }
}

/**
 * 生成旅行计划（兼容旧接口，内部使用轮询）
 */
export async function generateTripPlan(formData: TripFormData): Promise<TripPlanResponse> {
  // 1. 提交任务
  const { task_id } = await submitTripPlan(formData)

  // 2. 轮询结果（每3秒）
  return new Promise((resolve, reject) => {
    const interval = setInterval(async () => {
      try {
        const status = await pollTaskStatus(task_id)
        if (status.status === 'completed') {
          clearInterval(interval)
          resolve(status.result)
        } else if (status.status === 'failed') {
          clearInterval(interval)
          reject(new Error(status.error || t('api.generateTripPlanFailed')))
        }
        // status === 'processing' → 继续轮询
      } catch (err) {
        clearInterval(interval)
        reject(err)
      }
    }, 3000)
  })
}

/**
 * 按 task_id 获取结果
 */
export async function getResultByTaskId(taskId: string): Promise<{
  status: string
  result?: TripPlan
  graph_data?: KnowledgeGraphData
  error?: string
}> {
  try {
    const response = await apiClient.get(`/api/trip/result/task/${taskId}`)
    return response.data
  } catch (error: any) {
    console.error('获取任务结果失败:', error)
    throw new Error(error.response?.data?.detail || error.message || t('api.getResultFailed'))
  }
}

/**
 * 按 session_id 获取结果
 */
export async function getResultBySessionId(sessionId: string): Promise<{
  status: string
  result?: TripPlan
  graph_data?: KnowledgeGraphData
  error?: string
}> {
  try {
    const response = await apiClient.get(`/api/trip/result/session/${sessionId}`)
    return response.data
  } catch (error: any) {
    console.error('获取会话结果失败:', error)
    throw new Error(error.response?.data?.detail || error.message || t('api.getResultFailed'))
  }
}

/**
 * 按 plan_id 获取结果
 */
export async function getResultByPlanId(planId: string): Promise<{
  status: string
  result?: TripPlan
  graph_data?: KnowledgeGraphData
  error?: string
}> {
  try {
    const response = await apiClient.get(`/api/trip/result/plan/${planId}`)
    return response.data
  } catch (error: any) {
    console.error('获取计划结果失败:', error)
    throw new Error(error.response?.data?.detail || error.message || t('api.getResultFailed'))
  }
}

/**
 * SSE 订阅任务进度
 * @param taskId 任务ID
 * @param onMessage 收到消息时的回调
 * @param onError 发生错误时的回调
 * @param onComplete 完成时的回调
 * @returns EventSource 实例（可用于手动关闭）
 */
export function subscribeTaskProgress(
  taskId: string,
  onMessage: (data: {
    status: 'processing' | 'completed' | 'failed'
    progress?: number
    message?: string
    result?: TripPlan
    graph_data?: KnowledgeGraphData
    error?: string
  }) => void,
  onError?: (error: Event) => void,
  onComplete?: () => void
): EventSource {
  const eventSource = new EventSource(`${API_BASE_URL}/api/trip/progress/${taskId}`)

  eventSource.onmessage = (event) => {
    try {
      const data = JSON.parse(event.data)
      onMessage(data)

      // 如果任务完成或失败，自动关闭连接
      if (data.status === 'completed' || data.status === 'failed') {
        eventSource.close()
        onComplete?.()
      }
    } catch (err) {
      console.error('解析SSE消息失败:', err)
    }
  }

  eventSource.onerror = (error) => {
    console.error('SSE连接错误:', error)
    onError?.(error)
    // 出错时关闭连接
    eventSource.close()
  }

  return eventSource
}

/**
 * 获取聊天历史记录
 */
export async function getChatHistory(sessionId: string): Promise<{
  success: boolean
  messages: ChatMessage[]
}> {
  try {
    const response = await apiClient.get(`/api/chat/history/${sessionId}`)
    return response.data
  } catch (error: any) {
    console.error('获取聊天历史失败:', error)
    throw new Error(error.response?.data?.detail || error.message || t('api.getChatHistoryFailed'))
  }
}

/**
 * 发送聊天消息
 */
export async function sendChatMessage(
  message: string,
  tripPlan: TripPlan,
  history: ChatMessage[],
  sessionId?: string
): Promise<{
  success: boolean
  reply: string
  session_id?: string
}> {
  try {
    const response = await apiClient.post('/api/chat/ask', {
      message,
      trip_plan: tripPlan,
      history,
      session_id: sessionId
    })
    return response.data
  } catch (error: any) {
    console.error('发送聊天消息失败:', error)
    throw new Error(error.response?.data?.detail || error.message || t('api.sendChatMessageFailed'))
  }
}

/**
 * 健康检查
 */
export async function healthCheck(): Promise<any> {
  try {
    const response = await apiClient.get('/health')
    return response.data
  } catch (error: any) {
    console.error('健康检查失败:', error)
    throw new Error(error.message || t('api.healthCheckFailed'))
  }
}

export default apiClient
