import axios from 'axios'
import { ElMessage } from 'element-plus/es/components/message/index.mjs'

const request = axios.create({
  baseURL: '/api',
  timeout: 15000,
})

// 统一响应拦截：后端返回 {code, message, data}，自动解包取 data
request.interceptors.response.use(
  (resp) => {
    const body = resp.data
    if (body && typeof body.code !== 'undefined' && body.code !== 0) {
      ElMessage.error(body.message || '请求失败')
      return Promise.reject(body)
    }
    return body && typeof body.code !== 'undefined' ? body.data : body
  },
  (err) => {
    ElMessage.error(err.message || '网络错误')
    return Promise.reject(err)
  },
)

export default request
