import { request } from './client'

export type HandoverBox = {
  id: number
  交接箱编号: string
  所属项目: string
  交接日期: string
  送检人: string
  接收单位: string
  备注说明: string
  实物件总数: number
  已领取件数: number
  差异件数: number
  已核销件数: number
  领取单状态: string
}

export type BoxItem = {
  id: number
  box_id: number
  实物件号: string
  样品编号: string
  取样钻孔: string
  所属项目: string
  送检封条号: string
  扫录封条号?: string
  封条核对结果?: string
  领取结果?: string
  核销状态?: string
  试验编号?: string
  领样人?: string
  差异说明?: string
  备注说明?: string
}

export type BoxDetail = {
  box: HandoverBox
  receipt: Record<string, string | number | boolean> | null
  items: BoxItem[]
  consumed_lab_tests: { 实物件号: string; 样品编号: string; 试验编号: string; 核销状态: string }[]
  unresolved_discrepancies: string[]
}

export type ReceiptLineInput = {
  实物件号: string
  扫录封条号: string
  领取结果: string
  样品编号?: string
  差异说明?: string
}

type SubmitResult = {
  ok: boolean
  message: string
  entry?: {
    领取单号: string
    交接箱编号: string
    领取单状态: string
    items: BoxItem[]
    unresolved_discrepancies: string[]
  }
}

async function unwrap<T>(response: Response): Promise<T> {
  const data = (await response.json()) as T
  if (!response.ok) throw new Error('接口请求失败')
  return data
}

export async function listHandoverBoxes(projectId = '', keyword = ''): Promise<HandoverBox[]> {
  const params = new URLSearchParams()
  if (projectId) params.set('project_id', projectId)
  if (keyword) params.set('keyword', keyword)
  const data = await unwrap<{ items: HandoverBox[] }>(
    await request(`/api/sample-receipt/boxes?${params.toString()}`),
  )
  return data.items
}

export async function getHandoverBox(boxCode: string): Promise<BoxDetail> {
  return unwrap<BoxDetail>(await request(`/api/sample-receipt/boxes/${encodeURIComponent(boxCode)}`))
}

export async function submitReceipt(
  boxCode: string,
  receiver: string,
  lines: ReceiptLineInput[],
): Promise<SubmitResult> {
  return unwrap<SubmitResult>(
    await request('/api/sample-receipt/submit', {
      method: 'POST',
      body: JSON.stringify({ 交接箱编号: boxCode, 领样人: receiver, lines }),
    }),
  )
}

export async function registerLabTest(input: {
  实物件号: string
  试验项目: string
  试验人: string
}): Promise<{ ok: boolean; message: string; entry?: { 试验记录编号: string } }> {
  return unwrap(await request('/api/sample-receipt/lab-test/register', {
    method: 'POST',
    body: JSON.stringify({ 试验方法: 'GB/T 50123', ...input }),
  }))
}
