"""首次启动的演示数据。使用真实的业务流转和本地规则，不在初始化时请求外部接口。"""

from datetime import timedelta

from sqlalchemy import select

from .extensions import db
from .models import SummaryReport, Ticket, User, now
from .services.llm_service import generate_summary_report
from .services.tickets import apply_analysis, record_creation, transition

ACCOUNTS = [
    ("admin", "admin123", "系统管理员", "admin", "管理中心"),
    ("handler1", "handler123", "张敏", "handler", "客服专员"),
    ("handler2", "handler123", "李强", "handler", "技术支持"),
    ("user1", "user123", "王芳", "user", "普通用户"),
]

# 标题、正文、类型、当前状态、解决结果或驳回原因
SAMPLES = [
    ("支付成功却重复扣款", "昨晚买书时只点了一次支付，银行卡却收到两条扣款短信，金额都是89元，麻烦尽快核查。", "complaint", "pending", ""),
    ("快递停在中转站三天", "物流从周一开始一直显示到达中转站，周五要搬家了，能帮忙催一下吗？", "complaint", "assigned", ""),
    ("希望给收藏夹增加分组", "收藏的文具和家电混在一起不方便找，建议新增自定义分组功能，最好能批量移动。", "suggestion", "pending", ""),
    ("收不到登录验证码", "换了新手机后试了多次都没有收到验证码，检查过短信拦截，还是无法登录。", "complaint", "processing", ""),
    ("电子发票抬头填错了", "给单位采购的打印纸已经开票，财务说抬头少了两个字，请问能重新开具吗？", "consult", "resolved", "已指导提交红冲申请，重新开具的发票已发至邮箱。"),
    ("感谢客服耐心指导退货", "第一次在手机上操作退货，客服一步步教我预约上门取件，还提醒我保留凭证，很贴心。", "praise", "closed", "已将表扬转达客服小组并反馈用户。"),
    ("保温杯杯盖漏水", "杯子刚到两天，拧紧以后放在包里还是漏水，书本都湿了，想换一个杯盖。", "complaint", "processing", ""),
    ("订单页面频繁闪退", "升级客户端后打开订单详情就闪退，重装也没用，已经连续两天无法查看订单。", "complaint", "assigned", ""),
    ("申请线下门店停车券", "昨天逛商场忘记领取停车券，能在这里补领一张吗？", "consult", "rejected", "停车券由商场服务台发放，已告知补领渠道。"),
    ("配送员冒雨送货上门", "楼里电梯在检修，快递小哥还冒雨把两箱牛奶送到六楼，外包装一点都没湿，想给他点赞。", "praise", "closed", "已转告配送站点并登记表扬。"),
    ("退款一周还没到账", "售后页面显示退款完成已经一周了，原支付账户里还是查不到这笔钱，麻烦核对。", "complaint", "resolved", "已核对原路退款流水，银行确认到账并已回访。"),
    ("希望增加到货提醒", "经常买的猫粮最近断货了，建议商品恢复库存后自动发消息提醒，省得每天刷。", "suggestion", "processing", ""),
    ("充电时电池发烫冒烟", "新买的充电宝第一次接线就开始发烫，接口处还冒烟了。我已经停止使用，请尽快处理。", "complaint", "resolved", "已完成安全回访并安排回收检测，同批次产品已交质量部门核查。"),
    ("搜索结果总是重复", "搜‘儿童雨衣’时前几页有不少重复款式，想按尺码筛选，返回搜索页面后条件也丢了。", "complaint", "pending", ""),
    ("优惠券为什么用不了", "领到一张满200减30的优惠券，购物车合计219元，结算时显示不满足条件，请帮忙看下。", "consult", "closed", "已说明活动商品范围和优惠门槛，用户确认理解。"),
    ("账号绑定手机号能更换吗", "之前的手机卡已经注销了，现在还能用密码登录，想了解怎么修改绑定号码。", "consult", "closed", "用户已通过身份核验并完成手机号换绑。"),
    ("包裹显示签收但未收到", "运单显示昨天中午已签收，我问了家人和驿站都没有，快递员的电话也一直打不通。", "complaint", "resolved", "站点查明送错楼栋，已重新派送并确认收件。"),
    ("建议支持批量导出订单", "每月底都要整理采购明细，逐条复制很耗时，建议按月份批量导出订单和金额。", "suggestion", "assigned", ""),
    ("运动衫第一次洗就掉色", "按洗标用冷水手洗，白色袖口还是染成了蓝色，有照片可以提供，请协助处理。", "complaint", "closed", "经核实存在染色问题，已办理退货并反馈供应商。"),
    ("维修进度没人回信", "耳机寄到售后中心十天了，多次询问客服都说等通知，我想知道具体还要多久。", "complaint", "processing", ""),
    ("活动结束后还能补差价吗", "下单第二天商品就降价了40元，想问一下保价从下单还是签收开始算？", "consult", "closed", "已核实在保价期限内，差价已退回。"),
    ("新版界面字体更清楚了", "这次把常用按钮做大以后，家里老人自己就能找到订单了，整体体验很好，感谢开发团队。", "praise", "resolved", "已将使用反馈转交产品和开发团队。"),
    ("怀疑账号被盗", "凌晨收到异地登录提醒，账户里还有两笔不是我操作的支付记录，担心发生盗刷。", "complaint", "closed", "已协助冻结异常交易，用户完成身份核验和密码重置。"),
    ("咨询社区活动报名地点", "听邻居说周日有旧物交换活动，在哪里可以报名？", "consult", "rejected", "该活动由社区组织，已提供社区服务中心的咨询方式。"),
    ("花瓶到货后有明显开裂", "拆开包装发现瓶口有一条裂纹，底座也有破损，已经拍了开箱视频。", "complaint", "closed", "已核实破损并补发，用户确认新商品完好。"),
    ("建议加入夜间模式", "晚上看商品介绍时白色背景有些刺眼，希望增加跟随系统切换深色背景的功能。", "suggestion", "resolved", "已纳入下个版本的可用性评估，并告知建议人。"),
    ("快递能否延迟派送", "周末要回老家两天，包裹已经发货了，能请配送员等到周一再送吗？", "consult", "closed", "已与站点确认周一重新派送，用户已收件。"),
    ("售后回访很专业", "之前换货时担心配件不齐，售后专员主动回访确认型号，整个过程很顺利，值得表扬。", "praise", "closed", "感谢用户肯定，已记录优秀服务案例。"),
]


def seed_demo():
    # 只向空库写入一次。重启时不覆盖用户改动，也不恢复已删除的工单。
    if db.session.scalar(select(User.id).limit(1)) is not None:
        return
    today = now()
    users = []
    for username, password, name, role, department in ACCOUNTS:
        user = User(username=username, real_name=name, role=role, department=department,
                    email=f"{username}@example.com", created_at=today - timedelta(days=30))
        user.set_password(password)
        db.session.add(user)
        users.append(user)
    db.session.flush()
    admin, service, tech, customer = users
    tickets = []
    for i, (title, content, kind, status, note) in enumerate(SAMPLES):
        created = today - timedelta(days=i, hours=(i * 7) % 19, minutes=10)
        creator = [customer, service, tech, customer, admin][i % 5]
        reporter = customer.real_name if creator == customer else ["陈晨", "刘洋", "周宁", "林晓", "吴欣", "何平"][i % 6]
        ticket = Ticket(title=title, content=content, feedback_type=kind,
                        ticket_no=f"GD{created:%Y%m%d}DEMO{i + 1:04d}",
                        reporter_name=reporter, source=["web", "电话", "邮件", "小程序", "在线客服"][i % 5],
                        created_at=created, updated_at=created)
        record_creation(ticket, creator)
        if i != 13:
            apply_analysis(ticket, creator, {"enabled": False}, created + timedelta(seconds=3))

        handler = tech if ticket.category in ("平台体验", "账号与支付", "功能建议") else service
        if status == "rejected":
            transition(ticket, "reject", admin, comment=note, at=created + timedelta(hours=1))
        elif status != "pending":
            transition(ticket, "assign", admin, assignee=handler, at=created + timedelta(minutes=15))
            if status != "assigned":
                transition(ticket, "start", handler, at=created + timedelta(minutes=45))
            if status in ("resolved", "closed"):
                transition(ticket, "resolve", handler, resolution_note=note,
                           at=created + timedelta(hours=2 + i % 21))
            if status == "closed":
                transition(ticket, "close", admin, comment="已回访确认，工单归档",
                           at=created + timedelta(hours=30 + i % 12))
        tickets.append(ticket)

    date_range = f"{today.date() - timedelta(days=29)} 至 {today.date()}"
    report = SummaryReport(title="近30天投诉建议分析示例", date_range=date_range,
                           ticket_count=len(tickets), operator_name=admin.real_name,
                           **generate_summary_report(tickets, date_range, {"enabled": False}))
    db.session.add(report)
    db.session.commit()
