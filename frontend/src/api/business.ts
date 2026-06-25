// 订单 / 物流 / 售后 / 商品（模块 6 对接模块 3）。
import request from './request'

export const businessApi = {
  queryOrders: (phone: string) => request.post('/business/order/query', { phone }),
  getOrder: (orderId: number) => request.get(`/business/order/${orderId}`),
  logistics: (orderId: number) => request.get(`/business/logistics/${orderId}`),
  createTicket: (payload: Record<string, unknown>) =>
    request.post('/business/ticket/create', payload),
  getTicket: (ticketId: number) => request.get(`/business/ticket/${ticketId}`),
  getPolicy: (type: string) => request.get(`/business/ticket/policy/${type}`),
  searchProducts: (params: Record<string, unknown>) =>
    request.get('/business/products/search', { params }),
  getProduct: (productId: number) => request.get(`/business/products/${productId}`),
  listTickets: (params: { status?: string; page?: number; size?: number }) =>
    request.get('/business/tickets', { params }),
  updateTicketStatus: (ticketId: number, status: string) =>
    request.put(`/business/ticket/${ticketId}`, { status }),
}
