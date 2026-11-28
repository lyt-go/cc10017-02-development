<template>
  <section class="page" data-module="sample_receipt">
    <header class="page-head">
      <div>
        <h2>样品领取</h2>
        <p class="page-desc">
          按项目和交接箱打开样品领取单，逐件扫录封条登记实收件；封条冲突列差异件，补齐后再领取，室内试验登记核销实物件号。
        </p>
      </div>
    </header>

    <form class="filter-bar" @submit.prevent="reloadBoxes">
      <label class="filter-item">
        <span>所属项目</span>
        <select v-model="projectId" data-testid="filter-project" @change="reloadBoxes">
          <option value="">全部项目</option>
          <option v-for="proj in projects" :key="proj.项目编号" :value="proj.项目编号">
            {{ proj.项目编号 }} {{ proj.项目名称 }}
          </option>
        </select>
      </label>
      <label class="filter-item">
        <span>交接箱编号</span>
        <input v-model="keyword" data-testid="filter-box" placeholder="按交接箱编号检索" />
      </label>
      <button class="btn" data-testid="query" type="submit">查询</button>
      <button class="btn ghost" data-testid="reset" type="button" @click="resetFilters">重置条件</button>
    </form>

    <table class="data-table" data-testid="box-table">
      <thead>
        <tr>
          <th>交接箱编号</th><th>所属项目</th><th>送检人</th><th>交接日期</th>
          <th>实物件数</th><th>已领取</th><th>差异件</th><th>已核销</th><th>领取单状态</th><th>操作</th>
        </tr>
      </thead>
      <tbody>
        <tr v-for="box in boxes" :key="box.id" :data-testid="`box-row-${box.交接箱编号}`">
          <td>{{ box.交接箱编号 }}</td>
          <td>{{ box.所属项目 }}</td>
          <td>{{ box.送检人 }}</td>
          <td>{{ box.交接日期 }}</td>
          <td>{{ box.实物件总数 }}</td>
          <td>{{ box.已领取件数 }}</td>
          <td :class="{ 'error-text': box.差异件数 > 0 }">{{ box.差异件数 }}</td>
          <td>{{ box.已核销件数 }}</td>
          <td>{{ box.领取单状态 }}</td>
          <td class="row-actions">
            <button class="link" type="button" :data-testid="`open-${box.交接箱编号}`" @click="openBox(box.交接箱编号)">
              逐件核对
            </button>
          </td>
        </tr>
        <tr v-if="!boxes.length">
          <td colspan="10" class="empty-state">暂无交接箱，调整查询条件后重试</td>
        </tr>
      </tbody>
    </table>

    <div v-if="detail" class="modal-backdrop" data-testid="receipt-modal" @click.self="closeBox">
      <div class="modal receipt-modal">
        <h3>样品领取单 {{ detail.box.交接箱编号 }}</h3>
        <p class="page-desc">
          项目 {{ detail.box.所属项目 }} ｜ 领取单状态：
          <strong data-testid="receipt-status">{{ detail.box.领取单状态 }}</strong>
          <template v-if="detail.unresolved_discrepancies.length">
            ｜ 未解决差异：<span class="error-text">{{ detail.unresolved_discrepancies.join('、') }}</span>
          </template>
        </p>

        <label class="create-field">
          <span>领样人 / 接班试验员</span>
          <input v-model="receiver" data-testid="receiver" placeholder="登记本次领取的试验员" />
        </label>

        <table class="data-table" data-testid="item-table">
          <thead>
            <tr>
              <th>实物件号</th><th>样品编号</th><th>钻孔</th><th>送检封条号</th>
              <th>扫录封条号</th><th>核对结果</th><th>领取结果</th><th>核销 / 试验单</th><th>操作</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="item in detail.items" :key="item.id" :data-testid="`piece-${item.实物件号}`">
              <td>{{ item.实物件号 }}</td>
              <td>{{ item.样品编号 }}</td>
              <td>{{ item.取样钻孔 }}</td>
              <td>{{ item.送检封条号 }}</td>
              <td>
                <input
                  v-model="sealInputs[item.实物件号]"
                  :data-testid="`seal-${item.实物件号}`"
                  :disabled="item.领取结果 === '已领取'"
                  placeholder="扫录封条"
                />
              </td>
              <td>{{ item.封条核对结果 || '—' }}</td>
              <td :class="{ 'error-text': item.领取结果 === '差异件' }">
                {{ item.领取结果 || '待核对' }}
              </td>
              <td>
                <template v-if="item.核销状态 === '已核销'">
                  <span class="tag ok">{{ item.核销状态 }}</span>
                  <div class="sub-text">试验单 {{ item.试验编号 }}</div>
                </template>
                <template v-else>未核销</template>
              </td>
              <td class="row-actions">
                <template v-if="item.领取结果 !== '已领取'">
                  <button
                    class="link" type="button"
                    :data-testid="`claim-${item.实物件号}`"
                    @click="claimPiece(item, '已领取')"
                  >登记已领取</button>
                  <button
                    class="link danger" type="button"
                    :data-testid="`diff-${item.实物件号}`"
                    @click="claimPiece(item, '差异件')"
                  >列差异件</button>
                </template>
                <button
                  v-if="item.领取结果 === '已领取' && item.核销状态 !== '已核销'"
                  class="link" type="button"
                  :data-testid="`register-${item.实物件号}`"
                  @click="openRegister(item)"
                >登记试验</button>
              </td>
            </tr>
          </tbody>
        </table>

        <p v-if="detail.consumed_lab_tests.length" class="page-desc" data-testid="consumed">
          已消耗实物的试验单：
          <span v-for="row in detail.consumed_lab_tests" :key="row.实物件号" class="tag ok">
            {{ row.实物件号 }} → {{ row.试验编号 }}
          </span>
        </p>

        <div v-if="registerTarget" class="register-box" data-testid="register-box">
          <h4>室内试验登记 · 核销 {{ registerTarget.实物件号 }}</h4>
          <label class="create-field">
            <span>试验项目</span>
            <input v-model="testItem" data-testid="test-item" placeholder="如：常规物理力学试验" />
          </label>
          <label class="create-field">
            <span>试验人</span>
            <input v-model="testTester" data-testid="test-tester" :placeholder="receiver || '试验员'" />
          </label>
        </div>

        <footer class="page-foot modal-actions">
          <span v-if="message" :class="messageOk ? 'ok-text' : 'error-text'" data-testid="receipt-message">
            {{ message }}
          </span>
          <div class="page-actions">
            <button class="btn" type="button" @click="closeBox">关闭</button>
            <button
              v-if="registerTarget"
              class="btn primary" type="button" data-testid="submit-register"
              :disabled="submitting" @click="submitRegister"
            >
              确认登记并核销
            </button>
          </div>
        </footer>
      </div>
    </div>
  </section>
</template>

<script setup lang="ts">
import { onMounted, reactive, ref } from 'vue'

import { listEntries } from '@/api/backend-service'
import {
  getHandoverBox,
  listHandoverBoxes,
  registerLabTest,
  submitReceipt,
} from '@/api/sample-receipt'
import type { BoxDetail, BoxItem, HandoverBox } from '@/api/sample-receipt'

const projects = ref<{ 项目编号: string; 项目名称: string }[]>([])
const boxes = ref<HandoverBox[]>([])
const projectId = ref('')
const keyword = ref('')
const detail = ref<BoxDetail | null>(null)
const receiver = ref('')
const sealInputs = reactive<Record<string, string>>({})
const message = ref('')
const messageOk = ref(false)
const submitting = ref(false)
const registerTarget = ref<BoxItem | null>(null)
const testItem = ref('常规物理力学试验')
const testTester = ref('')

function flash(text: string, ok: boolean) {
  message.value = text
  messageOk.value = ok
}

async function reloadBoxes() {
  try {
    boxes.value = await listHandoverBoxes(projectId.value, keyword.value)
  } catch (error) {
    flash(error instanceof Error ? error.message : '交接箱读取失败', false)
  }
}

function resetFilters() {
  projectId.value = ''
  keyword.value = ''
  void reloadBoxes()
}

async function openBox(boxCode: string) {
  detail.value = await getHandoverBox(boxCode)
  message.value = ''
  registerTarget.value = null
  for (const item of detail.value.items) {
    sealInputs[item.实物件号] = item.扫录封条号 ?? ''
  }
}

function closeBox() {
  detail.value = null
  registerTarget.value = null
}

async function claimPiece(item: BoxItem, outcome: string) {
  if (!receiver.value.trim()) {
    flash('请先填写领样人', false)
    return
  }
  const seal = (sealInputs[item.实物件号] ?? '').trim()
  if (!seal) {
    flash(`实物件 ${item.实物件号} 缺少扫录封条号`, false)
    return
  }
  submitting.value = true
  try {
    const result = await submitReceipt(detail.value!.box.交接箱编号, receiver.value.trim(), [
      { 实物件号: item.实物件号, 扫录封条号: seal, 领取结果: outcome },
    ])
    if (!result.ok) {
      flash(result.message, false)
      return
    }
    flash(`${item.实物件号} 已登记为${outcome}`, true)
    detail.value = await getHandoverBox(detail.value!.box.交接箱编号)
    await reloadBoxes()
  } catch (error) {
    flash(error instanceof Error ? error.message : '领取登记失败', false)
  } finally {
    submitting.value = false
  }
}

function openRegister(item: BoxItem) {
  registerTarget.value = item
  testTester.value = receiver.value
  message.value = ''
}

async function submitRegister() {
  if (!registerTarget.value) return
  if (!testItem.value.trim() || !testTester.value.trim()) {
    flash('请填写试验项目和试验人', false)
    return
  }
  submitting.value = true
  try {
    const result = await registerLabTest({
      实物件号: registerTarget.value.实物件号,
      试验项目: testItem.value.trim(),
      试验人: testTester.value.trim(),
    })
    if (!result.ok) {
      flash(result.message, false)
      return
    }
    flash(`试验登记成功，试验记录编号 ${result.entry?.试验记录编号}`, true)
    registerTarget.value = null
    detail.value = await getHandoverBox(detail.value!.box.交接箱编号)
    await reloadBoxes()
  } catch (error) {
    flash(error instanceof Error ? error.message : '试验登记失败', false)
  } finally {
    submitting.value = false
  }
}

onMounted(async () => {
  try {
    const payload = await listEntries('project_register')
    projects.value = payload.items.map((row) => ({
      项目编号: String(row.项目编号),
      项目名称: String(row.项目名称),
    }))
  } catch {
    projects.value = []
  }
  await reloadBoxes()
})
</script>

<style scoped>
.receipt-modal {
  width: min(1080px, 94vw);
  max-height: 90vh;
  overflow: auto;
}
.receipt-modal .data-table input {
  width: 130px;
}
.tag {
  display: inline-block;
  padding: 2px 8px;
  border-radius: 10px;
  font-size: 12px;
  margin-right: 6px;
}
.tag.ok {
  background: #e6f4ea;
  color: #1e7e34;
}
.sub-text {
  font-size: 12px;
  color: #555;
}
.register-box {
  margin-top: 12px;
  padding: 12px 16px;
  border: 1px solid #d0d7de;
  border-radius: 8px;
  background: #fafbfc;
}
.modal-actions {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-top: 12px;
}
.ok-text {
  color: #1e7e34;
}
.link.danger {
  color: #b42318;
}
</style>
