import test from 'node:test'
import assert from 'node:assert/strict'
import { availableActions, downloadName, routeDestination } from '../src/utils/contracts.js'

test('未分派工单不能由处理员开始；其他处理员不能解决已分派工单', () => {
  const handler = { id: 2, role: 'handler' }
  assert.deepEqual(availableActions({ status: 'pending' }, handler), [])
  assert.deepEqual(availableActions({ status: 'processing', assignee_id: 3 }, handler), [])
  assert.ok(availableActions({ status: 'processing', assignee_id: '2' }, handler).includes('resolve'))
})

test('关闭后允许管理员重开，普通用户不能流转', () => {
  assert.deepEqual(availableActions({ status: 'closed' }, { role: 'admin' }), ['reopen'])
  assert.deepEqual(availableActions({ status: 'closed' }, { role: 'user' }), [])
})

test('登录重定向只接受站内业务路由', () => {
  assert.equal(routeDestination('user', '//example.org'), '/submit')
  assert.equal(routeDestination('handler', '/login'), '/dashboard')
  assert.equal(routeDestination('user', '/tickets/42?from=submit'), '/tickets/42?from=submit')
  assert.equal(routeDestination('handler', '/settings'), '/dashboard')
})

test('CSV 下载优先读取 RFC 5987 文件名，并处理缺失或错误编码', () => {
  assert.equal(downloadName("attachment; filename=tickets.csv; filename*=UTF-8''%E5%B7%A5%E5%8D%95.csv"), '工单.csv')
  assert.equal(downloadName("attachment; filename*=UTF-8''%not-valid; filename=backup.csv"), 'backup.csv')
  assert.equal(downloadName(''), '工单列表.csv')
})