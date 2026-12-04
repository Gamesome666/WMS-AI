<template>
  <div class="page-container">
    <el-tabs v-model="tab" class="ai-tabs">
      <!-- ============================ 模型配置 ============================ -->
      <el-tab-pane label="模型配置" name="llm">
        <div class="wms-card p-4">
          <div class="flex items-center gap-2 mb-3">
            <el-alert
              type="info"
              :closable="false"
              show-icon
              title="只有「默认」那一条会生效。保存后 3 秒内自动热生效，无需重启 AI 服务。"
              style="flex:1"
            />
            <el-button type="primary" :icon="Plus" @click="openLlm(null)">新增配置</el-button>
            <el-button :icon="Refresh" @click="loadLlm">刷新</el-button>
          </div>
          <el-table v-loading="loading.llm" :data="llmList" border stripe>
            <el-table-column prop="configName" label="配置名称" min-width="150" />
            <el-table-column prop="provider" label="协议" width="150" />
            <el-table-column prop="baseUrl" label="Base URL" min-width="280" show-overflow-tooltip />
            <el-table-column prop="model" label="模型" width="180" show-overflow-tooltip />
            <el-table-column label="api_key" width="170">
              <template #default="{ row }"><span class="mono">{{ row.apiKey || '—' }}</span></template>
            </el-table-column>
            <el-table-column prop="temperature" label="温度" width="80" />
            <el-table-column prop="maxTokens" label="max_tokens" width="110" />
            <el-table-column label="状态" width="150">
              <template #default="{ row }">
                <el-tag v-if="row.isDefault === 1" type="success" size="small">默认</el-tag>
                <el-tag v-else size="small" type="info">备用</el-tag>
                <el-tag v-if="row.enabled !== 1" type="danger" size="small" style="margin-left:4px">停用</el-tag>
              </template>
            </el-table-column>
            <el-table-column label="操作" width="240" fixed="right">
              <template #default="{ row }">
                <el-button link type="primary" @click="openLlm(row)">编辑</el-button>
                <el-button link type="primary" :disabled="row.isDefault === 1" @click="activate(row)">设为默认</el-button>
                <el-button link type="danger" :disabled="row.isDefault === 1" @click="removeLlm(row)">删除</el-button>
              </template>
            </el-table-column>
          </el-table>
        </div>

        <!-- 全局开关 -->
        <div class="wms-card p-4 mt-3">
          <div class="flex items-center gap-2 mb-3">
            <span class="font-medium">AI 全局开关</span>
            <span class="text-xs text-gray-400">影响所有对话：RAG 开关、召回条数、历史条数、专家并行</span>
            <el-button class="ml-auto" type="primary" :loading="loading.setting" @click="saveSettings">保存</el-button>
          </div>
          <el-table :data="settingRows" border size="small">
            <el-table-column prop="settingKey" label="键" width="220" />
            <el-table-column label="值" width="220">
              <template #default="{ row }">
                <el-switch
                  v-if="row.valueType === 'bool'"
                  :model-value="row.settingValue === '1'"
                  @update:model-value="(v) => (row.settingValue = v ? '1' : '0')"
                />
                <el-input v-else v-model="row.settingValue" size="small" />
              </template>
            </el-table-column>
            <el-table-column prop="valueType" label="类型" width="90" />
            <el-table-column prop="remark" label="说明" min-width="240" show-overflow-tooltip />
          </el-table>
        </div>
      </el-tab-pane>

      <!-- ========================= Agent 编排 ========================= -->
      <el-tab-pane label="Agent 编排" name="agent">
        <div class="wms-card p-4">
          <el-alert
            type="warning"
            :closable="false"
            show-icon
            title="这里是主管分派给各专家/技能的配置：关掉后主管不会再派单给它；system_prompt 留空即用代码内置提示词。"
            class="mb-3"
          />
          <el-table v-loading="loading.agent" :data="agentList" border stripe>
            <el-table-column prop="agentLabel" label="名称" min-width="140" />
            <el-table-column prop="agentKey" label="key" width="200">
              <template #default="{ row }"><span class="mono text-xs">{{ row.agentKey }}</span></template>
            </el-table-column>
            <el-table-column label="角色" width="90">
              <template #default="{ row }">
                <el-tag :type="row.role === 'skill' ? 'warning' : 'primary'" size="small">
                  {{ row.role === 'skill' ? '技能' : '专家' }}
                </el-tag>
              </template>
            </el-table-column>
            <el-table-column label="启用" width="90">
              <template #default="{ row }">
                <el-switch :model-value="row.enabled === 1" @update:model-value="(v) => toggleAgent(row, v)" />
              </template>
            </el-table-column>
            <el-table-column label="模型覆盖" width="170">
              <template #default="{ row }">
                <span :class="row.modelOverride ? 'mono text-xs' : 'text-gray-400 text-xs'">
                  {{ row.modelOverride || '跟随默认' }}
                </span>
              </template>
            </el-table-column>
            <el-table-column label="温度" width="80">
              <template #default="{ row }">{{ row.temperature ?? '—' }}</template>
            </el-table-column>
            <el-table-column prop="maxRounds" label="工具轮次" width="100" />
            <el-table-column prop="dispatchOrder" label="派单优先级" width="110" />
            <el-table-column prop="dispatchHint" label="路由提示" min-width="200" show-overflow-tooltip />
            <el-table-column label="操作" width="150" fixed="right">
              <template #default="{ row }">
                <el-button link type="primary" @click="openAgent(row)">编辑</el-button>
                <el-button link type="warning" @click="resetAgent(row)">恢复默认</el-button>
              </template>
            </el-table-column>
          </el-table>
        </div>
      </el-tab-pane>

      <!-- =========================== 知识库 =========================== -->
      <el-tab-pane label="知识库" name="kb">
        <div style="display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:12px">
          <div v-for="card in kbCards" :key="card.label" class="wms-card p-4">
            <div class="text-xs text-gray-400">{{ card.label }}</div>
            <div class="text-2xl font-semibold mt-1">{{ card.value }}</div>
            <div v-if="card.hint" class="text-xs text-gray-400 mt-1">{{ card.hint }}</div>
          </div>
        </div>

        <div class="wms-card p-4 mt-3">
          <div class="flex items-center gap-2">
            <el-button type="primary" :icon="Refresh" :loading="loading.rebuild" @click="doRebuild">
              重建索引
            </el-button>
            <span class="text-xs text-gray-400">扫描 docs/*.md 与 README.md，重新切片并生成向量</span>
            <el-tag v-if="rebuildInfo" type="success" size="small" class="ml-2">{{ rebuildInfo }}</el-tag>
          </div>

          <div class="flex items-center gap-2 mt-4">
            <el-input
              v-model="kbQuery"
              placeholder="检索测试，例如：冻结了怎么解冻"
              style="width: 380px"
              clearable
              @keyup.enter="doSearch"
            />
            <el-select v-model="kbTopK" style="width: 110px">
              <el-option v-for="n in [2, 4, 6, 8]" :key="n" :label="`Top ${n}`" :value="n" />
            </el-select>
            <el-button :loading="loading.search" @click="doSearch">检索</el-button>
          </div>

          <div v-if="kbHits.length" class="mt-3">
            <div v-for="hit in kbHits" :key="hit.chunkId" class="kb-hit">
              <div class="flex items-center gap-2">
                <el-tag size="small" type="success">{{ hit.score }}</el-tag>
                <span class="text-xs text-gray-500">
                  {{ hit.docTitle }} · 片段 {{ hit.chunkNo }}
                  <span class="text-gray-400">（bm25 {{ hit.bm25 }} / vec {{ hit.vectorScore }}）</span>
                </span>
              </div>
              <div class="text-sm mt-1 whitespace-pre-wrap">{{ clip(hit.content) }}</div>
            </div>
          </div>
          <el-empty v-else-if="searched" description="没有命中，试试换个说法或先重建索引" :image-size="60" />
        </div>

        <div class="wms-card p-4 mt-3">
          <div class="flex items-center gap-2 mb-3">
            <span class="font-medium">文档管理</span>
            <el-tag size="small" type="info">停用/草稿不会进入检索</el-tag>
            <div class="flex-1"></div>
            <el-button type="primary" size="small" :icon="Plus" @click="openDoc()">新建文档</el-button>
            <el-upload
              :show-file-list="false"
              :auto-upload="true"
              :http-request="doUpload"
              accept=".md,.txt,.csv,.json"
              style="display:inline-block"
            >
              <el-button size="small" :icon="Upload" :loading="loading.upload">上传文件</el-button>
            </el-upload>
            <el-button size="small" :icon="Refresh" @click="loadKb">刷新</el-button>
          </div>
          <el-table v-loading="loading.docs" :data="kbDocs" border size="small">
            <el-table-column prop="docCode" label="编码" width="130" show-overflow-tooltip />
            <el-table-column prop="title" label="标题" min-width="140" show-overflow-tooltip />
            <el-table-column prop="category" label="类别" width="80" />
            <el-table-column label="来源" width="70">
              <template #default="{ row }">
                <el-tag size="small" :type="row.sourceType === 'manual' ? 'warning' : 'info'">
                  {{ row.sourceType === 'manual' ? '手写' : '文件' }}
                </el-tag>
              </template>
            </el-table-column>
            <el-table-column label="字数" width="70">
              <template #default="{ row }">{{ row.contentChars ? row.contentChars : '—' }}</template>
            </el-table-column>
            <el-table-column prop="chunkCount" label="切片" width="60" />
            <el-table-column prop="version" label="版本" width="60" />
            <el-table-column label="状态" width="80">
              <template #default="{ row }">
                <el-tag size="small" :type="statusType(row.status)">{{ statusLabel(row.status) }}</el-tag>
              </template>
            </el-table-column>
            <el-table-column label="更新时间" width="130"><template #default="{ row }">{{ shortDate(row.updateTime) }}</template></el-table-column>
            <el-table-column label="操作" width="120">
              <template #default="{ row }">
                <el-button link type="primary" size="small" @click="openDoc(row)">编辑</el-button>
                <el-button link type="info" size="small" @click="openChunks(row)">切片</el-button>
                <el-dropdown trigger="click" style="margin-left:6px">
                  <el-button link type="primary" size="small">···</el-button>
                  <template #dropdown>
                    <el-dropdown-menu>
                      <el-dropdown-item :disabled="row.status === 'published'" @click="publishDoc(row)">
                        发布（重建向量）
                      </el-dropdown-item>
                      <el-dropdown-item :disabled="row.status === 'disabled'" @click="disableDoc(row)">
                        停用（移出检索）
                      </el-dropdown-item>
                      <el-dropdown-item divided @click="removeDoc(row)">删除</el-dropdown-item>
                    </el-dropdown-menu>
                  </template>
                </el-dropdown>
              </template>
            </el-table-column>
          </el-table>
        </div>
      </el-tab-pane>

      <!-- ======================= 自定义 Agent（L2-a） ======================= -->
      <el-tab-pane label="自定义 Agent" name="agentdef">
        <el-alert type="info" :closable="false" show-icon style="margin-bottom:12px">
          填表即可新增一位专家：写清「什么时候调用我」+ 系统提示词 + 勾选工具，发布后主管就能派活给它。
          无需改代码、无需重启服务（缓存 3 秒自动生效）。
        </el-alert>

        <div class="wms-card p-4">
          <div class="flex items-center gap-2 mb-3">
            <span class="font-medium">专家列表</span>
            <el-tag size="small" type="info">共 {{ agentDefs.length }} 位</el-tag>
            <div class="flex-1"></div>
            <el-button type="primary" size="small" :icon="Plus" @click="openAgentDef()">新增专家</el-button>
            <el-button size="small" :icon="Refresh" @click="loadAgentDefs">刷新</el-button>
          </div>
          <el-table v-loading="loading.agentdef" :data="agentDefs" border size="small">
            <el-table-column prop="agentKey" label="标识" width="160">
              <template #default="{ row }"><span class="mono text-xs">{{ row.agentKey }}</span></template>
            </el-table-column>
            <el-table-column label="名称" width="160">
              <template #default="{ row }">
                <div>{{ row.label }}</div>
                <el-tag size="small" :type="defStatusType(row.status)" style="margin-top:4px">
                  {{ defStatusLabel(row.status) }}
                </el-tag>
              </template>
            </el-table-column>
            <el-table-column prop="description" label="何时调用（description）" min-width="300" show-overflow-tooltip />
            <el-table-column label="工具" width="110" align="center">
              <template #default="{ row }">
                <el-tooltip v-if="row.tools.length" placement="top" :content="row.tools.join(' / ')">
                  <el-tag size="small" type="info">{{ row.tools.length }} 个</el-tag>
                </el-tooltip>
                <span v-else class="text-xs text-gray-400">未绑定</span>
              </template>
            </el-table-column>
            <el-table-column label="操作" width="270">
              <template #default="{ row }">
                <el-button link type="primary" size="small" @click="openAgentDef(row)">编辑</el-button>
                <el-button link type="success" size="small" @click="openTry(row)">试运行</el-button>
                <el-button
                  v-if="row.status !== 'published'"
                  link
                  type="warning"
                  size="small"
                  @click="publishAgentDef(row)"
                >
                  发布
                </el-button>
                <el-button v-else link type="info" size="small" @click="disableAgentDef(row)">下线</el-button>
                <el-button link type="danger" size="small" :disabled="!!row.builtin" @click="removeAgentDef(row)">
                  删除
                </el-button>
              </template>
            </el-table-column>
          </el-table>
        </div>
      </el-tab-pane>

      <el-tab-pane label="HTTP 工具" name="httptool">
        <el-alert type="info" :closable="false" show-icon style="margin-bottom:12px">
          把外部系统（TMS / SRM / 供应商门户）的接口注册成工具，专家就能直接调用。
          安全默认值：只允许 http/https、不跟重定向、强制超时、输出裁剪，<b>私网地址默认拦截</b>，
          每次调用都写审计日志。发布后 3 秒内专家即可调用，无需重启。
        </el-alert>

        <div class="wms-card p-4">
          <div class="flex items-center gap-2 mb-3">
            <span class="font-medium">外部工具</span>
            <el-tag size="small" type="info">共 {{ httpTools.length }} 个</el-tag>
            <div class="flex-1"></div>
            <el-button type="primary" size="small" :icon="Plus" @click="openHttpTool()">新增工具</el-button>
            <el-button size="small" :icon="Refresh" @click="loadHttpTools">刷新</el-button>
          </div>
          <el-table v-loading="loading.httptool" :data="httpTools" border size="small">
            <el-table-column prop="toolName" label="工具名" width="170">
              <template #default="{ row }"><span class="mono text-xs">{{ row.toolName }}</span></template>
            </el-table-column>
            <el-table-column label="名称 / 状态" width="150">
              <template #default="{ row }">
                <div>{{ row.label }}</div>
                <el-tag size="small" :type="defStatusType(row.status)" style="margin-top:4px">
                  {{ defStatusLabel(row.status) }}
                </el-tag>
              </template>
            </el-table-column>
            <el-table-column label="方法 / 地址" min-width="320" show-overflow-tooltip>
              <template #default="{ row }">
                <el-tag size="small" :type="row.method === 'GET' ? 'success' : 'warning'">{{ row.method }}</el-tag>
                <span class="mono text-xs ml-2">{{ row.urlTemplate }}</span>
              </template>
            </el-table-column>
            <el-table-column label="参数" width="120" show-overflow-tooltip>
              <template #default="{ row }">
                <span class="text-xs">{{ (row.params || []).join(', ') || '—' }}</span>
              </template>
            </el-table-column>
            <el-table-column label="私网" width="70" align="center">
              <template #default="{ row }">
                <el-tag v-if="row.allowPrivate" size="small" type="danger">允许</el-tag>
                <span v-else class="text-xs text-gray-400">拦截</span>
              </template>
            </el-table-column>
            <el-table-column label="操作" width="210">
              <template #default="{ row }">
                <el-button link type="primary" size="small" @click="openHttpTool(row)">编辑</el-button>
                <el-button link type="success" size="small" @click="openHttpTest(row)">测试</el-button>
                <el-button
                  v-if="row.status !== 'published'"
                  link
                  type="warning"
                  size="small"
                  @click="publishHttpTool(row)"
                >
                  发布
                </el-button>
                <el-button v-else link type="info" size="small" @click="disableHttpTool(row)">下线</el-button>
                <el-button link type="danger" size="small" @click="removeHttpTool(row)">删除</el-button>
              </template>
            </el-table-column>
          </el-table>
        </div>
      </el-tab-pane>
    </el-tabs>

    <!-- 知识库文档编辑 -->
    <el-dialog v-model="docDialog" :title="docForm.id ? '编辑文档' : '新建文档'" width="860px" top="6vh">
      <el-form :model="docForm" label-width="90px">
        <el-form-item label="标题">
          <el-input v-model="docForm.title" placeholder="如：售后与退货入库SOP" />
        </el-form-item>
        <el-form-item label="编码">
          <el-input v-model="docForm.docCode" placeholder="留空自动生成，如 sop-return" />
        </el-form-item>
        <el-form-item label="类别">
          <el-select v-model="docForm.category" style="width: 220px">
            <el-option v-for="c in kbCategories" :key="c" :label="c" :value="c" />
          </el-select>
          <span class="text-xs text-gray-400 ml-2">sop 类在检索时权重 ×1.15</span>
        </el-form-item>
        <el-form-item label="正文">
          <el-input
            v-model="docForm.content"
            type="textarea"
            :rows="16"
            placeholder="支持 Markdown。建议按「小节」分段，每段 200~600 字，检索命中更准。"
          />
        </el-form-item>
        <el-form-item label="保存后">
          <el-radio-group v-model="docForm.publishNow">
            <el-radio :value="true">直接发布（立即切片入库）</el-radio>
            <el-radio :value="false">先存草稿（不进检索）</el-radio>
          </el-radio-group>
        </el-form-item>
      </el-form>
      <template #footer>
        <span class="text-xs text-gray-400 mr-3">字数 {{ (docForm.content || '').length }}</span>
        <el-button @click="docDialog = false">取消</el-button>
        <el-button type="primary" :loading="loading.docSave" @click="saveDoc">保存</el-button>
      </template>
    </el-dialog>

    <!-- 切片预览 -->
    <el-drawer v-model="chunkDrawer" :title="`切片预览 · ${chunkDoc.title}`" size="640px">
      <div class="text-xs text-gray-500 mb-2">共 {{ chunkList.length }} 个切片；停用或草稿状态的文档不会参与检索。</div>
      <div v-for="c in chunkList" :key="c.id" class="kb-hit">
        <div class="text-xs text-gray-500">片段 {{ c.chunkNo }} · {{ c.chars }} 字</div>
        <div class="text-sm mt-1 whitespace-pre-wrap">{{ c.content }}</div>
      </div>
      <el-empty v-if="!chunkList.length" description="暂无切片（草稿或停用状态）" :image-size="60" />
    </el-drawer>

    <!-- 自定义 Agent 编辑 -->
    <el-dialog v-model="agentDefDialog" :title="agentDefForm.id ? '编辑专家' : '新增专家'" width="820px" top="6vh">
      <el-form :model="agentDefForm" label-width="120px">
        <el-form-item label="标识（key）">
          <el-input v-model="agentDefForm.agentKey" :disabled="!!agentDefForm.id" placeholder="小写字母开头，如 return_agent" />
        </el-form-item>
        <el-form-item label="显示名称">
          <el-input v-model="agentDefForm.label" placeholder="如：退货处理专家" />
        </el-form-item>
        <el-form-item label="何时调用">
          <el-input
            v-model="agentDefForm.description"
            type="textarea"
            :rows="3"
            placeholder="写清适用场景，主管靠这段话判断要不要派活，例如：当用户问「退货怎么入库」「退回的货能不能再卖」时调用。"
          />
        </el-form-item>
        <el-form-item label="系统提示词">
          <el-input
            v-model="agentDefForm.systemPrompt"
            type="textarea"
            :rows="10"
            placeholder="这位专家的角色与工作方式。建议写明：先调哪个工具、结论要求、字数上限。"
          />
        </el-form-item>
        <el-form-item label="绑定工具">
          <el-select
            v-model="agentDefForm.tools"
            multiple
            filterable
            collapse-tags
            collapse-tags-tooltip
            style="width: 100%"
            placeholder="勾选它可用的工具（至少要选一个才能发布）"
          >
            <el-option-group v-for="g in toolGroups" :key="g.name" :label="g.name">
              <el-option v-for="t in g.items" :key="t.name" :label="`${t.label}（${t.name}）`" :value="t.name">
                <span>{{ t.label }}</span>
                <span class="text-xs text-gray-400 ml-2">{{ t.name }}</span>
                <el-tag v-if="t.write" size="small" type="danger" style="margin-left:6px">写</el-tag>
              </el-option>
            </el-option-group>
          </el-select>
        </el-form-item>
        <el-form-item label="最大轮次">
          <el-input-number v-model="agentDefForm.maxRounds" :min="1" :max="6" />
          <span class="text-xs text-gray-400 ml-2">工具调用 + 总结的循环次数</span>
        </el-form-item>
        <el-form-item label="状态">
          <el-radio-group v-model="agentDefForm.status">
            <el-radio value="draft">草稿</el-radio>
            <el-radio value="published">发布（可被主管派单）</el-radio>
            <el-radio value="disabled">下线</el-radio>
          </el-radio-group>
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="agentDefDialog = false">取消</el-button>
        <el-button :loading="loading.agentDefSave" @click="saveAgentDef(false)">保存</el-button>
        <el-button type="primary" :loading="loading.agentDefSave" @click="saveAgentDef(true)">保存并发布</el-button>
      </template>
    </el-dialog>

    <!-- 试运行 -->
    <el-dialog v-model="tryDialog" :title="`试运行 · ${tryAgent.label}`" width="720px">
      <el-input v-model="tryQuestion" placeholder="输入一个用户可能问的问题，例如：客户退回来的货要怎么入库？" />
      <div class="mt-3">
        <el-button type="primary" :loading="loading.tryRun" @click="doTry">运行</el-button>
        <span v-if="tryResult" class="text-xs text-gray-500 ml-3">
          调用工具：{{ tryResult.toolsUsed?.length ? tryResult.toolsUsed.join(' → ') : '无' }}
        </span>
      </div>
      <div v-if="tryResult" class="mt-3 p-3 rounded bg-gray-50 whitespace-pre-wrap text-sm">{{ tryResult.answer }}</div>
    </el-dialog>

    <!-- 模型配置弹窗 -->
    <el-dialog v-model="llmDialog" :title="llmForm.id ? '编辑模型配置' : '新增模型配置'" width="620px">
      <el-form :model="llmForm" label-width="120px">
        <el-form-item label="配置名称">
          <el-input v-model="llmForm.configName" placeholder="如「opencode 默认」" />
        </el-form-item>
        <el-form-item label="协议">
          <el-select v-model="llmForm.provider" style="width: 100%">
            <el-option label="openai-compatible" value="openai-compatible" />
            <el-option label="azure" value="azure" />
            <el-option label="ollama" value="ollama" />
          </el-select>
        </el-form-item>
        <el-form-item label="Base URL">
          <el-input v-model="llmForm.baseUrl" placeholder="https://.../v1" />
        </el-form-item>
        <el-form-item label="api_key">
          <el-input v-model="llmForm.apiKey" placeholder="留空或保持打码值则不修改" show-password />
        </el-form-item>
        <el-form-item label="模型">
          <el-input v-model="llmForm.model" placeholder="deepseek-v4.1-flash" />
        </el-form-item>
        <el-form-item label="embedding 模型">
          <el-input v-model="llmForm.embeddingModel" placeholder="留空 = 用本地稀疏向量" />
        </el-form-item>
        <el-form-item label="temperature">
          <el-input-number v-model="llmForm.temperature" :min="0" :max="2" :step="0.1" />
        </el-form-item>
        <el-form-item label="max_tokens">
          <el-input-number v-model="llmForm.maxTokens" :min="128" :max="8192" :step="128" />
        </el-form-item>
        <el-form-item label="超时(ms)">
          <el-input-number v-model="llmForm.timeoutMs" :min="5000" :max="300000" :step="5000" />
        </el-form-item>
        <el-form-item label="设为默认">
          <el-switch v-model="llmForm.isDefaultBool" />
        </el-form-item>
        <el-form-item label="启用">
          <el-switch v-model="llmForm.enabledBool" />
        </el-form-item>
        <el-form-item label="备注">
          <el-input v-model="llmForm.remark" />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="llmDialog = false">取消</el-button>
        <el-button :loading="loading.test" @click="testConn">测试连通性</el-button>
        <el-button type="primary" :loading="loading.save" @click="saveLlm">保存</el-button>
      </template>
    </el-dialog>

    <!-- Agent 编辑弹窗 -->
    <el-dialog v-model="agentDialog" title="编辑 Agent 配置" width="720px">
      <el-form :model="agentForm" label-width="130px">
        <el-form-item label="key">
          <span class="mono text-xs">{{ agentForm.agentKey }}</span>
          <el-tag size="small" class="ml-2">{{ agentForm.role === 'skill' ? '技能' : '专家' }}</el-tag>
        </el-form-item>
        <el-form-item label="名称">
          <el-input v-model="agentForm.agentLabel" />
        </el-form-item>
        <el-form-item label="启用">
          <el-switch v-model="agentForm.enabledBool" />
        </el-form-item>
        <el-form-item label="模型覆盖">
          <el-input v-model="agentForm.modelOverride" placeholder="留空跟随默认模型" />
        </el-form-item>
        <el-form-item label="temperature">
          <el-input-number v-model="agentForm.temperature" :min="0" :max="2" :step="0.1" placeholder="留空跟随默认" />
        </el-form-item>
        <el-form-item label="工具轮次">
          <el-input-number v-model="agentForm.maxRounds" :min="0" :max="6" />
        </el-form-item>
        <el-form-item label="派单优先级">
          <el-input-number v-model="agentForm.dispatchOrder" :min="1" :max="999" />
        </el-form-item>
        <el-form-item label="路由提示">
          <el-input v-model="agentForm.dispatchHint" placeholder="一句话说明什么问题时派它" />
        </el-form-item>
        <el-form-item label="system_prompt">
          <el-input
            v-model="agentForm.systemPrompt"
            type="textarea"
            :rows="10"
            placeholder="留空表示使用代码内置 prompt"
          />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="agentDialog = false">取消</el-button>
        <el-button type="primary" :loading="loading.save" @click="saveAgent">保存</el-button>
      </template>
    </el-dialog>

    <!-- HTTP 工具编辑 -->
    <el-dialog v-model="httpDialog" :title="httpForm.id ? '编辑 HTTP 工具' : '新增 HTTP 工具'" width="820px" top="6vh">
      <el-form :model="httpForm" label-width="110px">
        <el-form-item label="工具名">
          <el-input v-model="httpForm.toolName" placeholder="小写字母开头，如 ext_stock_lookup" :disabled="!!httpForm.id" />
        </el-form-item>
        <el-form-item label="显示名称">
          <el-input v-model="httpForm.label" placeholder="如：查外部 ERP 库存" />
        </el-form-item>
        <el-form-item label="何时调用">
          <el-input
            v-model="httpForm.description"
            type="textarea"
            :rows="2"
            placeholder="告诉模型这个接口能查什么、返回哪些字段（至少 8 个字）"
          />
        </el-form-item>
        <el-form-item label="方法">
          <el-radio-group v-model="httpForm.method">
            <el-radio-button value="GET">GET</el-radio-button>
            <el-radio-button value="POST">POST</el-radio-button>
            <el-radio-button value="PUT">PUT</el-radio-button>
            <el-radio-button value="PATCH">PATCH</el-radio-button>
            <el-radio-button value="DELETE">DELETE</el-radio-button>
          </el-radio-group>
        </el-form-item>
        <el-form-item label="URL 模板">
          <el-input v-model="httpForm.urlTemplate" placeholder="http://host/api/stock?sku={sku}" />
          <div class="text-xs text-gray-400 mt-1">
            用 <span class="mono">{参数名}</span> 占位，模型会把填好的值替换进去
          </div>
        </el-form-item>
        <el-form-item label="参数说明">
          <el-input
            v-model="httpForm.paramHints"
            type="textarea"
            :rows="2"
            placeholder='JSON，例如 {"sku":"商品编码","warehouse":"仓库编码"}'
          />
        </el-form-item>
        <el-form-item label="响应取值路径">
          <el-input v-model="httpForm.responsePath" placeholder="如 data（留空返回整个响应）" />
        </el-form-item>
        <el-form-item label="超时 / 裁剪">
          <el-input-number v-model="httpForm.timeoutMs" :min="1000" :max="60000" :step="1000" />
          <span class="mx-2 text-xs text-gray-400">毫秒</span>
          <el-input-number v-model="httpForm.maxChars" :min="200" :max="20000" :step="500" />
          <span class="mx-2 text-xs text-gray-400">字符上限</span>
        </el-form-item>
        <el-form-item label="安全选项">
          <el-checkbox v-model="httpForm.readOnly">只读接口（不写外部系统）</el-checkbox>
          <el-checkbox v-model="httpForm.allowPrivate">允许访问私网地址</el-checkbox>
        </el-form-item>
        <el-form-item label="状态">
          <el-radio-group v-model="httpForm.status">
            <el-radio value="draft">草稿</el-radio>
            <el-radio value="published">发布（专家可调用）</el-radio>
            <el-radio value="disabled">下线</el-radio>
          </el-radio-group>
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="httpDialog = false">取消</el-button>
        <el-button type="primary" :loading="loading.httpSave" @click="saveHttpTool">保存</el-button>
      </template>
    </el-dialog>

    <!-- HTTP 工具测试 -->
    <el-dialog v-model="httpTestDialog" :title="`测试 · ${httpTestTool.label || ''}`" width="680px">
      <div class="text-xs text-gray-400 mb-2">
        真实发起一次请求，用于验证地址、鉴权与取值路径；调用会写入审计日志。
      </div>
      <el-form label-width="90px">
        <el-form-item v-for="p in httpTestParams" :key="p" :label="p">
          <el-input v-model="httpTestArgs[p]" :placeholder="httpHint(p)" />
        </el-form-item>
      </el-form>
      <el-button type="primary" size="small" :loading="loading.httpTest" @click="runHttpTest">发送请求</el-button>
      <div v-if="httpTestResult" class="mt-3">
        <el-tag size="small" :type="httpTestResult.ok ? 'success' : 'danger'">
          {{ httpTestResult.ok ? '成功' : httpTestResult.blocked ? '被安全策略拦截' : '失败' }}
        </el-tag>
        <span class="ml-2 text-xs text-gray-400">
          HTTP {{ httpTestResult.status }} · {{ httpTestResult.durationMs || 0 }} ms
        </span>
        <pre class="code-block mt-2">{{ httpTestText }}</pre>
      </div>
    </el-dialog>
  </div>
</template>

<script setup>
import { computed, onMounted, reactive, ref } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { Plus, Refresh, Upload } from '@element-plus/icons-vue'
import { agentConfigApi, agentDefApi, aiSettingApi, httpToolApi, kbApi, llmConfigApi } from '@/api/ai'

const tab = ref('llm')
const loading = reactive({
  llm: false,
  agent: false,
  docs: false,
  rebuild: false,
  search: false,
  save: false,
  test: false,
  setting: false,
  upload: false,
  docSave: false,
  agentdef: false,
  agentDefSave: false,
  tryRun: false,
  httptool: false,
  httpSave: false,
  httpTest: false,
})

/* ---------------- 模型配置 ---------------- */
const llmList = ref([])
const llmDialog = ref(false)
const llmForm = reactive({})

function emptyLlm() {
  return {
    id: null,
    configName: '',
    provider: 'openai-compatible',
    baseUrl: '',
    apiKey: '',
    model: 'deepseek-v4.1-flash',
    embeddingModel: '',
    temperature: 0.2,
    maxTokens: 1600,
    timeoutMs: 60000,
    isDefaultBool: false,
    enabledBool: true,
    remark: '',
  }
}

async function loadLlm() {
  loading.llm = true
  try {
    const res = await llmConfigApi.list()
    llmList.value = res || []
  } catch (e) {
    llmList.value = []
  } finally {
    loading.llm = false
  }
}

function openLlm(row) {
  Object.assign(llmForm, emptyLlm(), row ? {
    ...row,
    isDefaultBool: row.isDefault === 1,
    enabledBool: row.enabled === 1,
  } : {})
  llmDialog.value = true
}

function payloadOf(form) {
  const { isDefaultBool, enabledBool, ...rest } = form
  return { ...rest, isDefault: isDefaultBool ? 1 : 0, enabled: enabledBool ? 1 : 0 }
}

async function saveLlm() {
  loading.save = true
  try {
    const data = payloadOf(llmForm)
    if (data.id) await llmConfigApi.update(data)
    else await llmConfigApi.create(data)
    ElMessage.success('已保存，3 秒内生效')
    llmDialog.value = false
    await loadLlm()
  } finally {
    loading.save = false
  }
}

async function testConn() {
  loading.test = true
  try {
    const res = await llmConfigApi.test({
      baseUrl: llmForm.baseUrl,
      apiKey: llmForm.apiKey,
      model: llmForm.model,
    })
    const d = res || {}
    if (d.ok) ElMessage.success(`连通正常，${d.latencyMs} ms`)
    else ElMessage.error(`失败：${d.message}（${d.latencyMs} ms）`)
  } finally {
    loading.test = false
  }
}

async function activate(row) {
  await llmConfigApi.activate(row.id)
  ElMessage.success(`已切换默认配置：${row.configName}`)
  await loadLlm()
}

async function removeLlm(row) {
  try {
    await ElMessageBox.confirm(`删除配置「${row.configName}」？`, '确认', { type: 'warning' })
  } catch (e) {
    return
  }
  await llmConfigApi.remove(row.id)
  ElMessage.success('已删除')
  await loadLlm()
}

/* ---------------- 全局设置 ---------------- */
const settingRows = ref([])

async function loadSettings() {
  try {
    const res = await aiSettingApi.list()
    settingRows.value = res || []
  } catch (e) {
    settingRows.value = []
  }
}

async function saveSettings() {
  loading.setting = true
  try {
    await aiSettingApi.batch(settingRows.value.map((r) => ({
      settingKey: r.settingKey,
      settingValue: r.settingValue,
      valueType: r.valueType,
      remark: r.remark,
    })))
    ElMessage.success('已保存，3 秒内生效')
  } finally {
    loading.setting = false
  }
}

/* ---------------- Agent 编排 ---------------- */
const agentList = ref([])
const agentDialog = ref(false)
const agentForm = reactive({})

async function loadAgent() {
  loading.agent = true
  try {
    const res = await agentConfigApi.list()
    agentList.value = res || []
  } catch (e) {
    agentList.value = []
  } finally {
    loading.agent = false
  }
}

async function toggleAgent(row, val) {
  await agentConfigApi.toggle(row.agentKey, val)
  row.enabled = val ? 1 : 0
  ElMessage.success(`${row.agentLabel} 已${val ? '启用' : '停用'}`)
}

function openAgent(row) {
  Object.assign(agentForm, {
    ...row,
    enabledBool: row.enabled === 1,
    temperature: row.temperature ?? null,
  })
  agentDialog.value = true
}

async function saveAgent() {
  loading.save = true
  try {
    const { enabledBool, ...rest } = agentForm
    await agentConfigApi.update({ ...rest, enabled: enabledBool ? 1 : 0 })
    ElMessage.success('已保存')
    agentDialog.value = false
    await loadAgent()
  } finally {
    loading.save = false
  }
}

async function resetAgent(row) {
  try {
    await ElMessageBox.confirm(`恢复「${row.agentLabel}」的默认配置？将清空自定义 prompt 与模型覆盖。`, '确认', { type: 'warning' })
  } catch (e) {
    return
  }
  await agentConfigApi.reset(row.agentKey)
  ElMessage.success('已恢复默认')
  await loadAgent()
}

/* ---------------- 知识库 ---------------- */
const kbStats = ref({})
const kbDocs = ref([])
const kbQuery = ref('')
const kbTopK = ref(4)
const kbHits = ref([])
const searched = ref(false)
const rebuildInfo = ref('')

const kbCards = computed(() => {
  const s = kbStats.value
  const milvus = s.milvus || {}
  const emb = s.embedding || {}
  const isMilvus = s.vectorStore === 'milvus'
  return [
    { label: '文档数', value: s.docCount ?? '—' },
    { label: '切片数', value: s.chunkCount ?? '—', hint: isMilvus ? `Milvus 向量行数 ${s.milvusRows ?? 0}` : '本地稀疏向量' },
    {
      label: '向量引擎',
      value: isMilvus ? `Milvus ${milvus.version || ''}`.trim() : '本地稀疏（降级）',
      hint: isMilvus ? `${emb.model || s.embeddingModel || 'bge'} · ${emb.dim || 0} 维` : `词表 ${s.vocab ?? 0}`,
    },
    {
      label: 'RAG 状态',
      value: s.ragEnabled ? '已开启' : '已关闭',
      hint: `召回 Top${s.topK ?? 4} · 阈值 ${s.minScore ?? 0.15}`,
    },
  ]
})

async function loadKb() {
  try {
    const [s, d] = await Promise.all([kbApi.stats(), kbApi.docs()])
    kbStats.value = s || {}
    kbDocs.value = d || []
  } catch (e) {
    kbStats.value = {}
    kbDocs.value = []
  }
}

async function doRebuild() {
  loading.rebuild = true
  rebuildInfo.value = ''
  try {
    const res = await kbApi.rebuild()
    const d = res || {}
    rebuildInfo.value = `导入 ${d.documentCount} 篇 / ${d.chunkCount} 切片，用时 ${d.durationMs} ms`
    ElMessage.success('索引已重建')
    await loadKb()
  } catch (e) {
    ElMessage.error('重建失败，检查 AI 服务是否在线')
  } finally {
    loading.rebuild = false
  }
}

async function doSearch() {
  if (!kbQuery.value.trim()) {
    ElMessage.warning('先输入要检索的问题')
    return
  }
  loading.search = true
  searched.value = false
  try {
    const res = await kbApi.search(kbQuery.value.trim(), kbTopK.value)
    kbHits.value = (res && res.items) || []
    searched.value = true
  } catch (e) {
    kbHits.value = []
    searched.value = true
  } finally {
    loading.search = false
  }
}

function clip(text) {
  const s = String(text || '').replace(/\s+/g, ' ')
  return s.length > 220 ? `${s.slice(0, 220)}…` : s
}

/* ---------------- 知识库文档 CRUD（L1） ---------------- */
const docDialog = ref(false)
const docForm = reactive({})
const chunkDrawer = ref(false)
const chunkDoc = ref({})
const chunkList = ref([])
const kbCategories = computed(() => {
  const set = new Set(['sop', 'faq', 'doc', 'api'])
  ;(kbStats.value.categories || []).forEach((c) => c && set.add(c))
  return [...set]
})

function shortDate(v) {
  const s = String(v || '')
  return s.length >= 16 ? s.slice(0, 16).replace('T', ' ') : s
}
function statusLabel(s) {
  return ({ published: '已发布', draft: '草稿', disabled: '已停用' })[s] || s || '—'
}
function statusType(s) {
  return ({ published: 'success', draft: 'info', disabled: 'danger' })[s] || 'info'
}

function openDoc(row) {
  Object.keys(docForm).forEach((k) => delete docForm[k])
  if (row) {
    Object.assign(docForm, {
      id: row.id,
      title: row.title,
      docCode: row.docCode,
      category: row.category || 'sop',
      content: '',
      publishNow: true,
    })
    // 正文可能较大，单独按需拉取（Python 侧返回 { ok, doc:{...,content} }）
    kbApi
      .doc(row.id)
      .then((d) => {
        const doc = (d && d.doc) || d || {}
        docForm.content = doc.content || ''
      })
      .catch(() => {})
  } else {
    Object.assign(docForm, { title: '', docCode: '', category: 'sop', content: '', publishNow: true })
  }
  docDialog.value = true
}

async function saveDoc() {
  if (!docForm.title?.trim()) return ElMessage.warning('请填写标题')
  if (!docForm.content?.trim()) return ElMessage.warning('请填写正文')
  loading.docSave = true
  try {
    const payload = {
      title: docForm.title.trim(),
      docCode: (docForm.docCode || '').trim(),
      category: docForm.category || 'sop',
      content: docForm.content,
      publishNow: !!docForm.publishNow,
      sourceType: 'manual',
    }
    let res
    if (docForm.id) res = await kbApi.updateDoc(docForm.id, payload)
    else res = await kbApi.createDoc(payload)
    const doc = (res && res.doc) || {}
    ElMessage.success(
      docForm.publishNow ? `已发布：${doc.chunkCount ?? 0} 个切片已入向量库` : '已存为草稿（不参与检索）',
    )
    docDialog.value = false
    await loadKb()
  } catch (e) {
    ElMessage.error(e?.message || '保存失败')
  } finally {
    loading.docSave = false
  }
}

async function publishDoc(row) {
  await kbApi.setDocStatus(row.id, 'published')
  ElMessage.success('已发布并重建该文档的向量')
  await loadKb()
}

async function disableDoc(row) {
  await kbApi.setDocStatus(row.id, 'disabled')
  ElMessage.success('已停用，检索不会再命中')
  await loadKb()
}

async function removeDoc(row) {
  try {
    await ElMessageBox.confirm(`删除文档「${row.title}」？切片会一并清除。`, '确认', { type: 'warning' })
  } catch (e) {
    return
  }
  await kbApi.removeDoc(row.id)
  ElMessage.success('已删除')
  await loadKb()
}

async function openChunks(row) {
  chunkDoc.value = row
  chunkList.value = []
  chunkDrawer.value = true
  try {
    const res = await kbApi.docChunks(row.id)
    chunkList.value = (res && res.items) || []
  } catch (e) {
    chunkList.value = []
  }
}

async function doUpload(option) {
  const fd = new FormData()
  fd.append('file', option.file)
  fd.append('category', 'doc')
  loading.upload = true
  try {
    const res = await kbApi.upload(fd)
    ElMessage.success(`已导入：${res?.doc?.title || option.file.name}（${res?.doc?.chunkCount ?? 0} 切片）`)
    await loadKb()
    option.onSuccess?.(res)
  } catch (e) {
    ElMessage.error('上传失败，仅支持 .md/.txt/.csv/.json')
    option.onError?.(e)
  } finally {
    loading.upload = false
  }
}

/* ---------------- 自定义 Agent（L2-a） ---------------- */
const agentDefs = ref([])
const agentDefDialog = ref(false)
const agentDefForm = reactive({})
const toolList = ref([])
const tryDialog = ref(false)
const tryAgent = ref({})
const tryQuestion = ref('')
const tryResult = ref(null)

const toolGroups = computed(() => {
  const map = new Map()
  toolList.value.forEach((t) => {
    const g = t.group || 'other'
    if (!map.has(g)) map.set(g, [])
    map.get(g).push(t)
  })
  const GROUP_LABEL = {
    stock: '库存',
    order: '单据',
    alert: '预警',
    stats: '统计',
    location: '库位作业',
    quality: '效期质检',
    master: '主数据',
    kb: '知识库',
    other: '其他',
  }
  return [...map.entries()].map(([name, items]) => ({ name: GROUP_LABEL[name] || name, items }))
})

function defStatusLabel(s) {
  return ({ published: '已发布', draft: '草稿', disabled: '已下线' })[s] || s || '—'
}
function defStatusType(s) {
  return ({ published: 'success', draft: 'info', disabled: 'danger' })[s] || 'info'
}

async function loadAgentDefs() {
  loading.agentdef = true
  try {
    const [defs, tools] = await Promise.all([agentDefApi.list(), agentDefApi.tools()])
    // Python 侧直接返回数组（非 Java 的 { data: [...] } 信封）
    const defRows = Array.isArray(defs) ? defs : defs?.items || []
    const toolRows = Array.isArray(tools) ? tools : tools?.items || []
    agentDefs.value = defRows.map((d) => ({ ...d, tools: d.tools || [] }))
    toolList.value = toolRows.map((t) => ({
      name: t.toolName || t.name,
      label: t.label || t.toolName,
      group: t.groupName || t.group || 'other',
      write: !!(t.writeAccess ?? t.write),
    }))
  } catch (e) {
    agentDefs.value = []
    toolList.value = []
  } finally {
    loading.agentdef = false
  }
}

function openAgentDef(row) {
  Object.keys(agentDefForm).forEach((k) => delete agentDefForm[k])
  if (row) {
    Object.assign(agentDefForm, {
      id: row.id,
      agentKey: row.agentKey,
      label: row.label,
      description: row.description,
      systemPrompt: row.systemPrompt || '',
      tools: [...(row.tools || [])],
      maxRounds: row.maxRounds ?? 2,
      status: row.status || 'draft',
    })
  } else {
    Object.assign(agentDefForm, {
      agentKey: '',
      label: '',
      description: '',
      systemPrompt: '',
      tools: [],
      maxRounds: 2,
      status: 'draft',
    })
  }
  agentDefDialog.value = true
}

async function saveAgentDef(publish) {
  const f = agentDefForm
  if (!/^[a-z][a-z0-9_]{2,63}$/.test(f.agentKey || '')) return ElMessage.warning('标识需小写字母开头，可含数字和下划线，3~64 位')
  if (!f.label?.trim()) return ElMessage.warning('请填写显示名称')
  if ((f.description || '').trim().length < 8) return ElMessage.warning('「何时调用」至少 8 个字，主管靠它判断派单')
  if ((f.systemPrompt || '').trim().length < 20) return ElMessage.warning('系统提示词至少 20 字')
  if (publish && !(f.tools || []).length) return ElMessage.warning('发布前至少要绑定一个工具')

  loading.agentDefSave = true
  try {
    const payload = {
      agentKey: f.agentKey.trim(),
      label: f.label.trim(),
      description: f.description.trim(),
      systemPrompt: f.systemPrompt,
      tools: f.tools || [],
      maxRounds: f.maxRounds || 2,
      status: publish ? 'published' : f.status || 'draft',
    }
    const res = f.id ? await agentDefApi.update(f.id, payload) : await agentDefApi.create(payload)
    if (res && res.ok === false) throw new Error(res.message || '保存失败')
    ElMessage.success(publish ? '已发布，3 秒内主管即可派单给它' : '已保存')
    agentDefDialog.value = false
    await loadAgentDefs()
  } catch (e) {
    ElMessage.error(e?.message || '保存失败')
  } finally {
    loading.agentDefSave = false
  }
}

async function publishAgentDef(row) {
  try {
    const res = await agentDefApi.setStatus(row.id, 'published')
    if (res && res.ok === false) throw new Error(res.message || '发布失败')
    ElMessage.success('已发布')
    await loadAgentDefs()
  } catch (e) {
    ElMessage.error(e?.message || '发布失败：请先绑定工具')
  }
}

async function disableAgentDef(row) {
  await agentDefApi.setStatus(row.id, 'disabled')
  ElMessage.success('已下线')
  await loadAgentDefs()
}

async function removeAgentDef(row) {
  try {
    await ElMessageBox.confirm(`删除专家「${row.label}」？`, '确认', { type: 'warning' })
  } catch (e) {
    return
  }
  try {
    await agentDefApi.remove(row.id)
    ElMessage.success('已删除')
    await loadAgentDefs()
  } catch (e) {
    ElMessage.error(e?.message || '删除失败')
  }
}

function openTry(row) {
  tryAgent.value = row
  tryQuestion.value = ''
  tryResult.value = null
  tryDialog.value = true
}

async function doTry() {
  if (!tryQuestion.value.trim()) return ElMessage.warning('先输入一个问题')
  loading.tryRun = true
  tryResult.value = null
  try {
    const res = await agentDefApi.try(tryAgent.value.id, tryQuestion.value.trim())
    if (res && res.ok === false) throw new Error(res.message || '运行失败')
    tryResult.value = res || {}
  } catch (e) {
    ElMessage.error(e?.message || '试运行失败')
  } finally {
    loading.tryRun = false
  }
}

/* ---------------- HTTP 工具（L2-b） ---------------- */
const httpTools = ref([])
const httpDialog = ref(false)
const httpForm = reactive({})
const httpTestDialog = ref(false)
const httpTestTool = ref({})
const httpTestArgs = reactive({})
const httpTestResult = ref(null)

function emptyHttpTool() {
  return {
    id: null,
    toolName: '',
    label: '',
    description: '',
    method: 'GET',
    urlTemplate: '',
    paramHints: '',
    responsePath: '',
    timeoutMs: 8000,
    maxChars: 4000,
    readOnly: true,
    allowPrivate: false,
    status: 'draft',
  }
}

async function loadHttpTools() {
  loading.httptool = true
  try {
    const res = await httpToolApi.list()
    httpTools.value = Array.isArray(res) ? res : res?.items || []
  } finally {
    loading.httptool = false
  }
}

function openHttpTool(row) {
  Object.assign(httpForm, emptyHttpTool())
  if (row) {
    Object.assign(httpForm, {
      id: row.id,
      toolName: row.toolName,
      label: row.label,
      description: row.description,
      method: row.method,
      urlTemplate: row.urlTemplate,
      paramHints: typeof row.paramHints === 'string' ? row.paramHints : JSON.stringify(row.paramHints || ''),
      responsePath: row.responsePath || '',
      timeoutMs: row.timeoutMs || 8000,
      maxChars: row.maxChars || 4000,
      readOnly: !!row.readOnly,
      allowPrivate: !!row.allowPrivate,
      status: row.status,
    })
  }
  httpDialog.value = true
}

async function saveHttpTool() {
  if (!httpForm.toolName && !httpForm.id) return ElMessage.warning('请填写工具名')
  if (!httpForm.urlTemplate) return ElMessage.warning('请填写 URL 模板')
  loading.httpSave = true
  try {
    const payload = { ...httpForm }
    if (!payload.paramHints) payload.paramHints = ''
    const res = httpForm.id
      ? await httpToolApi.update(httpForm.id, payload)
      : await httpToolApi.create(payload)
    if (res && res.ok === false) throw new Error(res.message)
    ElMessage.success('已保存')
    httpDialog.value = false
    await loadHttpTools()
  } catch (e) {
    ElMessage.error(e.message || '保存失败')
  } finally {
    loading.httpSave = false
  }
}

async function publishHttpTool(row) {
  const res = await httpToolApi.setStatus(row.id, 'published')
  if (res && res.ok === false) return ElMessage.error(res.message)
  ElMessage.success('已发布，3 秒内专家即可调用')
  await loadHttpTools()
}

async function disableHttpTool(row) {
  const res = await httpToolApi.setStatus(row.id, 'disabled')
  if (res && res.ok === false) return ElMessage.error(res.message)
  ElMessage.success('已下线')
  await loadHttpTools()
}

async function removeHttpTool(row) {
  await ElMessageBox.confirm(`确认删除工具「${row.toolName}」？绑定关系会一并清除。`, '提示', { type: 'warning' })
  const res = await httpToolApi.remove(row.id)
  if (res && res.ok === false) return ElMessage.error(res.message)
  ElMessage.success('已删除')
  await loadHttpTools()
}

function openHttpTest(row) {
  httpTestTool.value = row
  httpTestResult.value = null
  Object.keys(httpTestArgs).forEach((k) => delete httpTestArgs[k])
  ;(row.params || []).forEach((p) => {
    httpTestArgs[p] = ''
  })
  httpTestDialog.value = true
}

const httpTestParams = computed(() => httpTestTool.value?.params || [])

function httpHint(p) {  const hints = httpTestTool.value?.paramHints
  if (!hints || typeof hints !== 'object') return p
  return hints[p] || p
}

async function runHttpTest() {
  loading.httpTest = true
  try {
    const res = await httpToolApi.test(httpTestTool.value.id, { ...httpTestArgs })
    httpTestResult.value = res
  } catch (e) {
    httpTestResult.value = { ok: false, status: 0, error: e.message }
  } finally {
    loading.httpTest = false
  }
}

const httpTestText = computed(() => {
  const r = httpTestResult.value
  if (!r) return ''
  if (!r.ok) {
    return JSON.stringify({ error: r.error, status: r.status, preview: r.preview || r.body }, null, 2)
  }
  return JSON.stringify(r.data, null, 2)
})

onMounted(async () => {
  await Promise.all([loadLlm(), loadSettings(), loadAgent()])
  await Promise.all([loadKb(), loadAgentDefs(), loadHttpTools()])
})
</script>

<style scoped>
.mono {
  font-family: Consolas, Monaco, 'Courier New', monospace;
}
.ai-tabs :deep(.el-tabs__header) {
  margin-bottom: 12px;
}
.kb-hit {
  border-left: 3px solid var(--el-color-success);
  background: #f8fafc;
  padding: 8px 10px;
  border-radius: 4px;
  margin-bottom: 8px;
}
</style>
