"""不依赖外部网络的中文关键词规则。相同输入始终得到相同结果。"""

from collections import Counter

TERMS = {
    "产品质量": ("质量", "故障", "破损", "损坏", "瑕疵", "开裂", "掉色", "异味", "漏水", "发烫",
             "冒烟", "电池", "断裂", "坏了", "无法开机", "缺件", "做工"),
    "物流配送": ("物流", "配送", "快递", "包裹", "发货", "送达", "签收", "丢件", "驿站", "运单", "派送"),
    "售后服务": ("客服", "售后", "退款", "退货", "换货", "保修", "维修", "退换", "服务态度", "回访"),
    "账号与支付": ("登录", "账号", "账户", "支付", "扣款", "验证码", "密码", "余额", "盗刷", "绑定", "充值"),
    "功能建议": ("建议", "希望增加", "新增", "功能", "批量", "导出", "提醒", "夜间模式", "收藏夹"),
    "平台体验": ("页面", "卡顿", "闪退", "加载", "搜索", "体验", "广告", "崩溃", "白屏", "按钮", "界面"),
    "价格与发票": ("价格", "发票", "开票", "优惠券", "差价", "保价", "折扣", "涨价", "促销", "税号"),
}
NEXT_STEPS = {
    "产品质量": "请保留商品及问题照片，我们会安排质量核查并协助处理退换。",
    "物流配送": "我们会核对运单和配送记录，并向您反馈最新进度。",
    "售后服务": "我们会核实服务记录，安排专员跟进并反馈处理方案。",
    "账号与支付": "我们会通过安全渠道核对账号和交易状态，请勿提供密码或验证码。",
    "功能建议": "我们会将使用场景和需求提交产品团队评估。",
    "平台体验": "请告知设备型号和客户端版本，方便技术人员定位问题。",
    "价格与发票": "我们会核对订单金额、活动规则及开票信息，并向您说明办理方式。",
    "其他": "我们会核实相关情况，并尽快向您反馈。",
}
TYPES = {"complaint": "投诉", "suggestion": "建议", "consult": "咨询", "praise": "表扬"}
DANGER = ("冒烟", "起火", "漏电", "人身安全", "盗刷", "被盗", "泄露", "重复扣款", "紧急")
SERIOUS = ("发烫", "丢件", "丢失", "多次", "一直", "无法", "未收到", "一周", "严重", "崩溃", "投诉")
NEGATIVE = ("不满意", "太差", "失望", "超时", "破损", "损坏", "延误", "没到账", "失败", "态度差")
POSITIVE = ("满意", "感谢", "表扬", "耐心", "很好", "好评", "点赞", "贴心", "专业")


def analyze_by_rules(title, content, feedback_type):
    text = f"{title} {content}"
    matches = {category: [word for word in words if word in text]
               for category, words in TERMS.items()}
    category = max(matches, key=lambda c: sum(2 if w in title else 1 for w in matches[c]))
    if not matches[category]:
        category = "功能建议" if feedback_type == "suggestion" else "其他"

    urgent = any(w in text for w in DANGER)
    serious = any(w in text for w in SERIOUS)
    if urgent or feedback_type == "complaint" or any(w in text for w in NEGATIVE):
        sentiment, score = "negative", 0.95 if urgent else (0.85 if serious else 0.72)
    elif feedback_type == "praise" or any(w in text for w in POSITIVE):
        sentiment, score = "positive", 0.92
    else:
        sentiment, score = "neutral", 0.5

    if urgent:
        priority = "urgent"
    elif serious and sentiment == "negative":
        priority = "high"
    elif feedback_type in ("suggestion", "praise") and sentiment != "negative":
        priority = "low"
    else:
        priority = "medium"

    words = matches.get(category, []) + [w for w in DANGER + SERIOUS + NEGATIVE + POSITIVE if w in text]
    words.extend([category, TYPES[feedback_type], {"positive": "认可", "neutral": "反馈", "negative": "待跟进"}[sentiment]])
    keywords = list(dict.fromkeys(words))[:5]
    if feedback_type == "praise" and not urgent:
        reply = "您好，感谢您的肯定！我们会向相关同事转达您的鼓励，继续提升服务质量。"
    else:
        intro = "很抱歉给您带来不便。" if sentiment == "negative" else "感谢您的反馈。"
        reply = "您好，" + intro + NEXT_STEPS[category]
    summary = content.replace("\n", " ").split("。")[0].strip() or title
    return {"category": category, "sentiment": sentiment, "sentiment_score": score,
            "priority": priority, "summary": summary[:100] + "。", "keywords": keywords,
            "suggested_reply": reply, "analysis_source": "fallback"}


def report_facts(tickets):
    categories = Counter(t.category for t in tickets)
    return {
        "total": len(tickets),
        "negative": sum(t.sentiment == "negative" for t in tickets),
        "resolved": sum(t.status in ("resolved", "closed") for t in tickets),
        "urgent_open": sum(t.priority == "urgent" and t.status in ("pending", "assigned", "processing")
                           for t in tickets),
        "top_issues": [{"category": name, "count": count}
                       for name, count in categories.most_common(5)],
    }


def report_by_rules(facts):
    issues = facts["top_issues"]
    content = (f"本期收到 {facts['total']} 条工单，其中负面反馈 {facts['negative']} 条，"
               f"已解决或关闭 {facts['resolved']} 条，仍有 {facts['urgent_open']} 条紧急工单待跟进。")
    actions = {
        "产品质量": "汇总高频故障及商品批次，安排抽检并跟进退换结果。",
        "物流配送": "对长时间未更新的运单设置预警，与承运方逐单核实。",
        "售后服务": "检查退款与回访时限，为超时工单指定跟进人员。",
        "账号与支付": "核查支付回调及对账记录，优先处理异常扣款。",
        "功能建议": "按反馈频次整理需求清单，邀请用户验证原型。",
        "平台体验": "按设备和客户端版本复现问题，跟踪修复后的发生率。",
        "价格与发票": "在订单页明确展示优惠计算方式和开票进度。",
        "其他": "复核未分类反馈，补充分类规则。",
    }
    if issues:
        content += "反馈较集中的类别有" + "、".join(
            f"{item['category']}（{item['count']} 条）" for item in issues[:3]
        ) + "。"
    return {"content": content, "top_issues": issues,
            "recommendations": [actions[i["category"]] for i in issues[:3]],
            "source": "fallback"}
