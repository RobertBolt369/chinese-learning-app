#!/usr/bin/env python3
"""
Import ~145 specialized Chinese words (7 domains) with English & Vietnamese meanings,
examples, and memory techniques, plus backfill English meanings for HSK 1-4 from hsk_1_4_vi.json.
"""

import json
import sqlite3
from datetime import datetime, timezone
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / "data"
DB_PATH = DATA_DIR / "vocab.db"
HSK_CACHE = DATA_DIR / "hsk_1_4_vi.json"

# Format: (hanzi, pinyin, meaning_vi, meaning_en, tag, example, note_with_mnemonic)
SPECIALIZED_WORDS = [
    # 1. Đời sống (21 từ)
    ("生活", "shēng huó", "Đời sống, sinh hoạt", "life; daily living", "Đời sống",
     "我们的日常生活很丰富。", "Hán-Việt: Sinh hoạt. 生 (sinh) + 活 (sống, bộ Thủy 氵 + lưỡi 舌 -> có nước mới sống)."),
    ("房租", "fáng zū", "Tiền thuê nhà", "rent (for a house/apartment)", "Đời sống",
     "每个月初都要交房租。", "Hán-Việt: Phòng tô. 租 có bộ Hòa 禾 (lúa) -> xưa trả tiền thuê bằng thóc."),
    ("水电费", "shuǐ diàn fèi", "Tiền điện nước", "water and electricity bill; utilities", "Đời sống",
     "这个月的水电费比上个月高。", "Hán-Việt: Thủy điện phí. 水 (nước) + 电 (điện) + 费 (chi phí)."),
    ("外卖", "wài mài", "Đồ ăn giao tận nơi", "food delivery; takeout", "Đời sống",
     "太忙了，我们点外卖吧。", "Hán-Việt: Ngoại mại (bán mang ra ngoài)."),
    ("快递", "kuài dì", "Chuyển phát nhanh", "express delivery; courier", "Đời sống",
     "你的快递已经送到楼下了。", "Hán-Việt: Khoái đệ (gửi nhanh). 快 (nhanh) + 递 (chuyển giao)."),
    ("打折", "dǎ zhé", "Giảm giá, chiết khấu", "discount; on sale", "Đời sống",
     "这家店今天打八折。", "Lưu ý: 打八折 = trả 80% (tức giảm 20%). 折 là bẻ gãy giá xuống."),
    ("垃圾分类", "lā jī fēn lèi", "Phân loại rác", "waste sorting; garbage classification", "Đời sống",
     "请大家做好垃圾分类。", "Hán-Việt: Lạp cấp phân loại. 垃圾 đều có bộ Thổ 土."),
    ("邻居", "lín jū", "Hàng xóm, láng giềng", "neighbor", "Đời sống",
     "我的新邻居非常热情。", "Hán-Việt: Lân cư. 居 có bộ Thi 尸 (mái nhà) + 古 (cũ)."),
    ("家务", "jiā wù", "Việc nhà", "housework; household chores", "Đời sống",
     "周末我经常帮妈妈做家务。", "Hán-Việt: Gia vụ. 家 (nhà) + 务 (công việc)."),
    ("超市", "chāo shì", "Siêu thị", "supermarket", "Đời sống",
     "我去超市买点儿水果。", "Hán-Việt: Siêu thị. 超 (siêu) + 市 (chợ)."),
    ("加班", "jiā bān", "Tăng ca, làm thêm giờ", "work overtime", "Đời sống",
     "今天公司很忙，我得加班。", "Hán-Việt: Gia ban. 加 (thêm) + 班 (ca làm)."),
    ("堵车", "dǔ chē", "Tắc đường, kẹt xe", "traffic jam", "Đời sống",
     "早上上班经常堵车。", "堵 có bộ Thổ 土 (đất đá chắn ngang) + 者 -> chặn xe lại."),
    ("物业", "wù yè", "Ban quản lý tòa nhà / Chung cư", "property management", "Đời sống",
     "有问题可以找小区物业。", "Hán-Việt: Vật nghiệp. Rất hay dùng khi thuê chung cư."),
    ("习惯", "xí guàn", "Thói quen, quen với", "habit; be used to", "Đời sống",
     "我已经习惯早睡早起了。", "Hán-Việt: Tập quán. 习 (luyện) + 贯 (xuyên suốt)."),
    ("押金", "yā jīn", "Tiền đặt cọc", "security deposit", "Đời sống",
     "租房子通常要交一个月押金。", "Hán-Việt: Áp kim (tiền giữ lại làm tin)."),
    ("收据", "shōu jù", "Biên lai, hóa đơn thu tiền", "receipt", "Đời sống",
     "交钱后别忘了拿收据。", "Hán-Việt: Thu cứ (bằng chứng đã thu tiền)."),
    ("保质期", "bǎo zhì qī", "Hạn sử dụng", "shelf life; expiration date", "Đời sống",
     "买牛奶时要注意看保质期。", "Hán-Việt: Bảo chất kỳ (thời gian bảo đảm chất lượng)."),
    ("充电宝", "chōng diàn bǎo", "Sạc dự phòng", "power bank", "Đời sống",
     "出门旅游记得带充电宝。", "Liên tưởng: Cục bảo bối (宝) nạp điện (充电)."),
    ("扫码", "sǎo mǎ", "Quét mã QR", "scan QR code", "Đời sống",
     "这里可以用微信扫码付款。", "扫 (quét) + 码 (mã)."),
    ("空调", "kōng tiáo", "Điều hòa, máy lạnh", "air conditioner", "Đời sống",
     "夏天不开空调太热了。", "Hán-Việt: Không điều (điều chỉnh không khí)."),
    ("电梯", "diàn tī", "Thang máy", "elevator; lift", "Đời sống",
     "我们坐电梯上十楼吧。", "Hán-Việt: Điện thê (cầu thang chạy bằng điện)."),

    # 2. Học tập (21 từ)
    ("专业", "zhuān yè", "Chuyên ngành", "major; specialty", "Học tập",
     "你的大学专业是什么？", "Hán-Việt: Chuyên nghiệp."),
    ("奖学金", "jiǎng xué jīn", "Học bổng", "scholarship", "Học tập",
     "她今年获得了全额奖学金。", "Hán-Việt: Tưởng học kim (tiền thưởng học tập)."),
    ("论文", "lùn wén", "Luận văn, bài nghiên cứu", "thesis; dissertation; paper", "Học tập",
     "我正在写毕业论文。", "Hán-Việt: Luận văn. 论 có bộ Ngôn 讠."),
    ("笔记", "bǐ jì", "Ghi chép, vở ghi", "notes; take notes", "Học tập",
     "上课时要认真记笔记。", "Hán-Việt: Bút ký. 笔 (bộ Trúc 竹 + 毛)."),
    ("复习", "fù xí", "Ôn tập", "review; revise", "Học tập",
     "考试前要好好复习生词。", "Hán-Việt: Phục tập (lặp lại việc học)."),
    ("预习", "yù xí", "Chuẩn bị bài trước", "preview (a lesson)", "Học tập",
     "明天的新课你预习了吗？", "Hán-Việt: Dự tập (học trước). Đối lập 复习."),
    ("词汇", "cí huì", "Từ vựng", "vocabulary", "Học tập",
     "扩大词汇量对阅读很有帮助。", "Hán-Việt: Từ vựng."),
    ("语法", "yǔ fǎ", "Ngữ pháp", "grammar", "Học tập",
     "汉语语法其实没有那么难。", "Hán-Việt: Ngữ pháp."),
    ("成绩", "chéng jì", "Thành tích, điểm số", "grade; score; achievement", "Học tập",
     "他这次考试的成绩很好。", "Hán-Việt: Thành tích."),
    ("图书馆", "tú shū guǎn", "Thư viện", "library", "Học tập",
     "我喜欢去图书馆自习。", "Hán-Việt: Đồ thư quán."),
    ("导师", "dǎo shī", "Giảng viên hướng dẫn", "advisor; supervisor; mentor", "Học tập",
     "我的导师对研究要求很严格。", "Hán-Việt: Đạo sư."),
    ("效率", "xiào lǜ", "Hiệu suất, hiệu quả", "efficiency", "Học tập",
     "用联想记忆法能提高学习效率。", "Hán-Việt: Hiệu suất."),
    ("学位", "xué wèi", "Học vị, bằng cấp", "academic degree", "Học tập",
     "他获得了计算机科学硕士学位。", "Hán-Việt: Học vị."),
    ("研究生", "yán jiū shēng", "Học viên cao học / Nghiên cứu sinh", "graduate student; postgraduate", "Học tập",
     "我打算毕业后考研究生。", "Hán-Việt: Nghiên cứu sinh."),
    ("实习", "shí xí", "Thực tập", "internship; practice", "Học tập",
     "大四学生通常要去公司实习。", "Hán-Việt: Thực tập."),
    ("及格", "jí gé", "Đạt điểm qua môn", "pass an exam", "Học tập",
     "这次考试六十分才算及格。", "Hán-Việt: Cập cách (đạt chuẩn)."),
    ("教材", "jiào cái", "Giáo trình", "textbook; teaching material", "Học tập",
     "这套汉语教材非常实用。", "Hán-Việt: Giáo tài."),
    ("听力", "tīng lì", "Kỹ năng nghe", "listening comprehension", "Học tập",
     "每天听新闻可以提高听力。", "Hán-Việt: Thính lực."),
    ("口语", "kǒu yǔ", "Khẩu ngữ, kỹ năng nói", "spoken language; speaking", "Học tập",
     "多跟中国朋友聊天能练好口语。", "Hán-Việt: Khẩu ngữ."),
    ("记忆法", "jì yì fǎ", "Phương pháp ghi nhớ", "memory technique; mnemonic", "Học tập",
     "联想记忆法非常有效。", "Hán-Việt: Ký ức pháp."),
    ("联想", "lián xiǎng", "Liên tưởng", "association; associate", "Học tập",
     "通过画面联想更容易记住汉字。", "Hán-Việt: Liên tưởng."),

    # 3. Chính trị (20 từ)
    ("政府", "zhèng fǔ", "Chính phủ", "government", "Chính trị",
     "政府出台了新的环保政策。", "Hán-Việt: Chính phủ."),
    ("政策", "zhèng cè", "Chính sách", "policy", "Chính trị",
     "这项经济政策很有效。", "Hán-Việt: Chính sách. 策 có bộ Trúc 竹."),
    ("外交", "wài jiāo", "Ngoại giao", "diplomacy; foreign affairs", "Chính trị",
     "两国加强了外交合作。", "Hán-Việt: Ngoại giao."),
    ("主权", "zhǔ quán", "Chủ quyền", "sovereignty", "Chính trị",
     "每个国家都尊重彼此的主权。", "Hán-Việt: Chủ quyền."),
    ("协议", "xié yì", "Hiệp định, thỏa thuận", "agreement; treaty", "Chính trị",
     "双方正式签署了合作协议。", "Hán-Việt: Hiệp nghị."),
    ("法律", "fǎ lǜ", "Pháp luật", "law", "Chính trị",
     "人人都必须遵守法律。", "Hán-Việt: Pháp luật."),
    ("选举", "xuǎn jǔ", "Bầu cử", "election; elect", "Chính trị",
     "今年将举行全国选举。", "Hán-Việt: Tuyển cử."),
    ("民主", "mín zhǔ", "Dân chủ", "democracy; democratic", "Chính trị",
     "民主制度保障公民的权利。", "Hán-Việt: Dân chủ."),
    ("改革", "gǎi gé", "Cải cách", "reform", "Chính trị",
     "教育改革带来了很多变化。", "Hán-Việt: Cải cách."),
    ("国会", "guó huì", "Quốc hội", "parliament; congress; national assembly", "Chính trị",
     "国会正在讨论新法案。", "Hán-Việt: Quốc hội."),
    ("代表", "dài biǎo", "Đại biểu, đại diện", "representative; delegate", "Chính trị",
     "他作为青年代表发言。", "Hán-Việt: Đại biểu."),
    ("和平", "hé píng", "Hòa bình", "peace", "Chính trị",
     "世界人民都向往和平。", "Hán-Việt: Hòa bình."),
    ("宪法", "xiàn fǎ", "Hiến pháp", "constitution", "Chính trị",
     "宪法是国家的根本大法。", "Hán-Việt: Hiến pháp."),
    ("公民", "gōng mín", "Công dân", "citizen", "Chính trị",
     "每个公民都有受教育的权利。", "Hán-Việt: Công dân."),
    ("大使馆", "dà shǐ guǎn", "Đại sứ quán", "embassy", "Chính trị",
     "办签证需要去大使馆。", "Hán-Việt: Đại sứ quán."),
    ("签证", "qiān zhèng", "Thị thực (Visa)", "visa", "Chính trị",
     "我的旅游签证已经办好了。", "Hán-Việt: Thiêm chứng (ký xác nhận)."),
    ("峰会", "fēng huì", "Hội nghị thượng đỉnh", "summit meeting", "Chính trị",
     "各国领导人出席了国际峰会。", "Hán-Việt: Phong hội (đỉnh núi 峰 + hội họp 会)."),
    ("制裁", "zhì cái", "Trừng phạt, chế tài", "sanction", "Chính trị",
     "国际社会对违约行为实施制裁。", "Hán-Việt: Chế tài."),
    ("舆论", "yú lùn", "Dư luận", "public opinion", "Chính trị",
     "这件事引起了广泛的社会舆论。", "Hán-Việt: Dư luận."),
    ("腐败", "fǔ bài", "Tham nhũng, hủ bại", "corruption", "Chính trị",
     "政府坚决打击腐败现象。", "Hán-Việt: Hủ bại."),

    # 4. Các dòng họ (20 từ)
    ("姓", "xìng", "Họ (họ tên)", "surname; family name", "Dòng họ",
     "请问您贵姓？", "Chiết tự: 女 (phụ nữ) + 生 (sinh ra) -> Thời mẫu hệ, con theo họ mẹ."),
    ("张", "Zhāng", "Họ Trương", "Zhang (surname)", "Dòng họ",
     "张老师今天没来上课。", "Hán-Việt: Trương. Bộ Cung 弓 + 长 (kéo căng cung)."),
    ("王", "Wáng", "Họ Vương", "Wang (surname)", "Dòng họ",
     "王先生是我们的经理。", "Hán-Việt: Vương (vua)."),
    ("李", "Lǐ", "Họ Lý", "Li (surname)", "Dòng họ",
     "小李非常聪明。", "Hán-Việt: Lý (cây mận: 木 trên + 子 dưới)."),
    ("刘", "Liú", "Họ Lưu", "Liu (surname)", "Dòng họ",
     "刘大哥帮了我很多忙。", "Hán-Việt: Lưu. Có bộ Đao 刂 bên phải."),
    ("陈", "Chén", "Họ Trần", "Chen (surname)", "Dòng họ",
     "陈医生很细心。", "Hán-Việt: Trần."),
    ("杨", "Yáng", "Họ Dương", "Yang (surname)", "Dòng họ",
     "杨小姐会说三国语言。", "Hán-Việt: Dương (cây dương liễu, bộ 木)."),
    ("黄", "Huáng", "Họ Hoàng / Huỳnh", "Huang (surname)", "Dòng họ",
     "黄老板的生意越做越大。", "Hán-Việt: Hoàng (màu vàng)."),
    ("赵", "Zhào", "Họ Triệu", "Zhao (surname)", "Dòng họ",
     "赵教授在大学教历史。", "Hán-Việt: Triệu. Đứng đầu Bách gia tính."),
    ("吴", "Wú", "Họ Ngô", "Wu (surname)", "Dòng họ",
     "吴阿姨做菜特别好吃。", "Hán-Việt: Ngô."),
    ("周", "Zhōu", "Họ Chu / Châu", "Zhou (surname)", "Dòng họ",
     "周同学是我最好的朋友。", "Hán-Việt: Chu / Châu."),
    ("阮", "Ruǎn", "Họ Nguyễn", "Nguyen (surname)", "Dòng họ",
     "我姓阮，来自越南。", "Hán-Việt: Nguyễn. Rất cần khi giới thiệu tên người Việt."),
    ("范", "Fàn", "Họ Phạm", "Fan (surname)", "Dòng họ",
     "范先生是越南著名的企业家。", "Hán-Việt: Phạm."),
    ("武", "Wǔ", "Họ Vũ / Võ", "Wu (surname)", "Dòng họ",
     "武同学非常喜欢运动。", "Hán-Việt: Vũ / Võ."),
    ("黎", "Lí", "Họ Lê", "Li / Le (surname)", "Dòng họ",
     "黎小姐是我的大学同学。", "Hán-Việt: Lê."),
    ("胡", "Hú", "Họ Hồ", "Hu (surname)", "Dòng họ",
     "胡先生在河内工作。", "Hán-Việt: Hồ."),
    ("郑", "Zhèng", "Họ Trịnh", "Zheng (surname)", "Dòng họ",
     "郑经理今天去出差了。", "Hán-Việt: Trịnh."),
    ("林", "Lín", "Họ Lâm", "Lin (surname)", "Dòng họ",
     "林医生在医院很有名。", "Hán-Việt: Lâm (rừng cây: 2 chữ 木 ghép lại)."),
    ("家族", "jiā zú", "Gia tộc, dòng họ", "clan; family lineage", "Dòng họ",
     "这是一个历史悠久的家族。", "Hán-Việt: Gia tộc."),
    ("祖先", "zǔ xiān", "Tổ tiên", "ancestor; forefather", "Dòng họ",
     "我们每年清明节都祭拜祖先。", "Hán-Việt: Tổ tiên. 祖 có bộ Kỳ 礻 (tế lễ)."),

    # 5. Y sinh (21 từ)
    ("细胞", "xì bāo", "Tế bào", "cell (biology)", "Y sinh",
     "人体由无数个细胞组成。", "Hán-Việt: Tế bào."),
    ("基因", "jī yīn", "Gen (di truyền)", "gene", "Y sinh",
     "科学家正在研究这种疾病的基因。", "Phiên âm tiếng Anh 'Gene' (jīyīn) -> nghe giống 'gi-in'."),
    ("病毒", "bìng dú", "Virus", "virus", "Y sinh",
     "这种病毒传染速度很快。", "Hán-Việt: Bệnh độc. 病 có bộ Nạch 疒."),
    ("细菌", "xì jūn", "Vi khuẩn", "bacteria", "Y sinh",
     "洗手可以减少手上的细菌。", "Hán-Việt: Tế khuẩn."),
    ("免疫", "miǎn yì", "Miễn dịch", "immunity; immune", "Y sinh",
     "多运动可以提高免疫力。", "Hán-Việt: Miễn dịch."),
    ("疫苗", "yì miáo", "Vắc-xin (Vaccine)", "vaccine", "Y sinh",
     "接种疫苗能有效预防传染病。", "Hán-Việt: Dịch miêu."),
    ("诊断", "zhěn duàn", "Chẩn đoán", "diagnose; diagnosis", "Y sinh",
     "医生需要做进一步检查才能诊断。", "Hán-Việt: Chẩn đoán."),
    ("症状", "zhèng zhuàng", "Triệu chứng", "symptom", "Y sinh",
     "发烧和咳嗽是常见的症状。", "Hán-Việt: Chứng trạng."),
    ("处方", "chǔ fāng", "Đơn thuốc / Toa thuốc", "prescription", "Y sinh",
     "请拿着处方去一楼药房拿药。", "Hán-Việt: Xử phương."),
    ("手术", "shǒu shù", "Phẫu thuật", "surgery; operation", "Y sinh",
     "今天的手术非常成功。", "Hán-Việt: Thủ thuật (手 tay + 术 kỹ thuật)."),
    ("临床", "lín chuáng", "Lâm sàng", "clinical", "Y sinh",
     "这种新药已经进入临床试验阶段。", "Hán-Việt: Lâm sàng (临 đến + 床 giường bệnh)."),
    ("抗生素", "kàng shēng sù", "Kháng sinh", "antibiotic", "Y sinh",
     "不要随便滥用抗生素。", "Hán-Việt: Kháng sinh tố."),
    ("血压", "xuè yā", "Huyết áp", "blood pressure", "Y sinh",
     "老人需要定期测量血压。", "Hán-Việt: Huyết áp."),
    ("血糖", "xuè táng", "Đường huyết", "blood sugar; blood glucose", "Y sinh",
     "空腹血糖正常值是多少？", "Hán-Việt: Huyết đường."),
    ("过敏", "guò mǐn", "Dị ứng", "allergy; allergic", "Y sinh",
     "我对海鲜和花粉过敏。", "Hán-Việt: Quá mẫn (nhạy cảm quá mức)."),
    ("传染", "chuán rǎn", "Truyền nhiễm, lây lan", "infect; contagious", "Y sinh",
     "流感很容易在人群中传染。", "Hán-Việt: Truyền nhiễm."),
    ("康复", "kāng fù", "Hồi phục, phục hồi sức khỏe", "recover; rehabilitation", "Y sinh",
     "祝您早日康复！", "Hán-Việt: Khang phục."),
    ("麻醉", "má zuì", "Gây mê, gây tê", "anesthesia", "Y sinh",
     "手术前需要进行局部麻醉。", "Hán-Việt: Ma túy (làm tê liệt cảm giác)."),
    ("体检", "tǐ jiǎn", "Khám sức khỏe tổng quát", "physical examination; medical checkup", "Y sinh",
     "公司每年组织一次全员体检。", "Hán-Việt: Thể kiểm (kiểm tra cơ thể)."),
    ("蛋白质", "dàn bái zhì", "Protein (Chất đạm)", "protein", "Y sinh",
     "鸡蛋和牛奶富含蛋白质。", "Hán-Việt: Đản bạch chất (đản = trứng, bạch = lòng trắng)."),
    ("急诊", "jí zhěn", "Cấp cứu", "emergency room; emergency treatment", "Y sinh",
     "病人需要立即送往急诊室。", "Hán-Việt: Cấp chẩn."),

    # 6. Logistics (21 từ)
    ("物流", "wù liú", "Logistics (Hậu cần / Vận chuyển)", "logistics", "Logistics",
     "电商的发展带动了物流行业。", "Hán-Việt: Vật lưu (dòng chảy hàng hóa)."),
    ("供应链", "gōng yìng liàn", "Chuỗi cung ứng", "supply chain", "Logistics",
     "我们需要优化全球供应链。", "Hán-Việt: Cung ứng liên. 链 có bộ Kim 钅."),
    ("仓库", "cāng kù", "Kho hàng", "warehouse", "Logistics",
     "这批货暂时存放在仓库里。", "Hán-Việt: Thương khố."),
    ("报关", "bào guān", "Khai báo hải quan", "customs declaration", "Logistics",
     "货物出口前必须先报关。", "Hán-Việt: Báo quan."),
    ("清关", "qīng guān", "Thông quan", "customs clearance", "Logistics",
     "这批货正在等待清关。", "Hán-Việt: Thanh quan."),
    ("集装箱", "jí zhuāng xiāng", "Container (Công-ten-nơ)", "shipping container", "Logistics",
     "港口停放着很多集装箱。", "Hán-Việt: Tập trang tương."),
    ("提单", "tí dān", "Vận đơn (Bill of Lading)", "bill of lading", "Logistics",
     "请核对提单上的收货人信息。", "Hán-Việt: Đề đơn."),
    ("运费", "yùn fèi", "Cước vận chuyển", "freight; shipping cost", "Logistics",
     "海运的运费比空运便宜很多。", "Hán-Việt: Vận phí."),
    ("库存", "kù cún", "Hàng tồn kho", "inventory; stock", "Logistics",
     "系统显示这件商品库存不足。", "Hán-Việt: Khố tồn."),
    ("分拣", "fēn jiǎn", "Phân loại hàng (Sorting)", "sorting (goods)", "Logistics",
     "自动化分拣系统提高了速度。", "Hán-Việt: Phân giản."),
    ("收货人", "shōu huò rén", "Người nhận hàng (Consignee)", "consignee; recipient", "Logistics",
     "请填写收货人的联系电话。", "Hán-Việt: Thu hóa nhân."),
    ("进出口", "jìn chū kǒu", "Xuất nhập khẩu", "import and export", "Logistics",
     "他家公司专门做进出口贸易。", "Hán-Việt: Tiến xuất khẩu."),
    ("海运", "hǎi yùn", "Vận tải đường biển", "sea freight; ocean shipping", "Logistics",
     "大宗货物一般选择海运。", "Hán-Việt: Hải vận."),
    ("空运", "kōng yùn", "Vận tải hàng không", "air freight; air shipping", "Logistics",
     "急需的样品可以走空运。", "Hán-Việt: Không vận."),
    ("关税", "guān shuì", "Thuế hải quan", "customs duty; tariff", "Logistics",
     "进口电子产品需要缴纳关税。", "Hán-Việt: Quan thuế."),
    ("装卸", "zhuāng xiè", "Bốc xếp hàng hóa", "loading and unloading", "Logistics",
     "码头工人正在装卸货物。", "Hán-Việt: Trang tá (装 chất lên, 卸 dỡ xuống)."),
    ("托盘", "tuō pán", "Pallet (Kệ kê hàng)", "pallet", "Logistics",
     "叉车把托盘上的货物搬进仓库。", "Hán-Việt: Thác bàn (mâm đỡ hàng)."),
    ("货代", "huò dài", "Đại lý giao nhận (Forwarder)", "freight forwarder", "Logistics",
     "我们委托货代公司安排船期。", "Viết tắt của 货运代理 (Hóa vận đại lý)."),
    ("签收", "qiān shōu", "Ký nhận hàng", "sign for delivery", "Logistics",
     "请本人核对无误后再签收。", "Hán-Việt: Thiêm thu."),
    ("破损", "pò sǔn", "Hư hỏng, vỡ nát (hàng hóa)", "damaged; broken", "Logistics",
     "运输过程中如果货物破损可以理赔。", "Hán-Việt: Phá tổn."),
    ("追踪", "zhuī zōng", "Theo dõi đơn hàng (Tracking)", "tracking; trace", "Logistics",
     "输入单号可以实时追踪物流状态。", "Hán-Việt: Truy tung (lần theo dấu vết)."),

    # 7. Kỹ thuật (21 từ)
    ("技术", "jì shù", "Kỹ thuật, công nghệ", "technology; technique", "Kỹ thuật",
     "这项工程需要很高的技术。", "Hán-Việt: Kỹ thuật."),
    ("工程师", "gōng chéng shī", "Kỹ sư", "engineer", "Kỹ thuật",
     "他是一名软件工程师。", "Hán-Việt: Công trình sư."),
    ("设备", "shè bèi", "Thiết bị, máy móc", "equipment; device", "Kỹ thuật",
     "工厂引进了一批新设备。", "Hán-Việt: Thiết bị."),
    ("维修", "wéi xiū", "Bảo trì, sửa chữa", "maintenance; repair", "Kỹ thuật",
     "机器出现故障，需要立即维修。", "Hán-Việt: Duy tu."),
    ("参数", "cān shù", "Thông số (kỹ thuật)", "parameter; specification", "Kỹ thuật",
     "请仔细检查产品的技术参数。", "Hán-Việt: Tham số."),
    ("图纸", "tú zhǐ", "Bản vẽ kỹ thuật", "blueprint; technical drawing", "Kỹ thuật",
     "工人正在按图纸施工。", "Hán-Việt: Đồ chỉ."),
    ("精度", "jīng dù", "Độ chính xác", "precision; accuracy", "Kỹ thuật",
     "这台机床的加工精度非常高。", "Hán-Việt: Tinh độ."),
    ("自动化", "zì dòng huà", "Tự động hóa", "automation", "Kỹ thuật",
     "工厂已经实现了生产自动化。", "Hán-Việt: Tự động hóa."),
    ("故障", "gù zhàng", "Sự cố, hỏng hóc", "fault; malfunction; breakdown", "Kỹ thuật",
     "系统故障已经排除了。", "Hán-Việt: Cố chướng."),
    ("传感器", "chuán gǎn qì", "Cảm biến (Sensor)", "sensor", "Kỹ thuật",
     "温度传感器用来监测机器热量。", "Hán-Việt: Truyền cảm khí."),
    ("电路", "diàn lù", "Mạch điện", "electrical circuit", "Kỹ thuật",
     "电路短路会导致跳闸。", "Hán-Việt: Điện lộ."),
    ("调试", "tiáo shì", "Hiệu chỉnh, chạy thử (Debug)", "debug; commissioning; calibrate", "Kỹ thuật",
     "新系统安装后还需要调试几天。", "Hán-Việt: Điều thí."),
    ("人工智能", "rén gōng zhì néng", "Trí tuệ nhân tạo (AI)", "artificial intelligence", "Kỹ thuật",
     "人工智能正在改变各行各业。", "Hán-Việt: Nhân công trí năng."),
    ("数据库", "shù jù kù", "Cơ sở dữ liệu (Database)", "database", "Kỹ thuật",
     "系统把所有词汇保存在数据库里。", "Hán-Việt: Số cứ khố (kho dữ liệu)."),
    ("服务器", "fú wù qì", "Máy chủ (Server)", "server", "Kỹ thuật",
     "本地服务器已经成功启动。", "Hán-Việt: Phục vụ khí."),
    ("接口", "jiē kǒu", "Giao diện kết nối / Cổng (API / Port)", "interface; port; API", "Kỹ thuật",
     "前端通过接口获取数据。", "Hán-Việt: Tiếp khẩu (cửa tiếp nối)."),
    ("电压", "diàn yā", "Điện áp", "voltage", "Kỹ thuật",
     "使用前请确认电源电压是否匹配。", "Hán-Việt: Điện áp."),
    ("芯片", "xīn piàn", "Vi mạch, chip bán dẫn", "chip; microchip; semiconductor", "Kỹ thuật",
     "智能手机需要高性能芯片。", "Hán-Việt: Tâm phiến (mảnh lõi)."),
    ("功耗", "gōng hào", "Công suất tiêu thụ", "power consumption", "Kỹ thuật",
     "这款新处理器的功耗非常低。", "Hán-Việt: Công hao."),
    ("校准", "jiào zhǔn", "Hiệu chuẩn (Calibration)", "calibration; calibrate", "Kỹ thuật",
     "测量仪器需要定期校准。", "Hán-Việt: Hiệu chuẩn."),
    ("防火墙", "fáng huǒ qiáng", "Tường lửa (Firewall)", "firewall", "Kỹ thuật",
     "防火墙可以保护网络安全。", "Hán-Việt: Phòng hỏa tường."),
]


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def main() -> None:
    if not DB_PATH.exists():
        raise FileNotFoundError(f"Khong tim thay {DB_PATH}")

    now = utc_now()
    inserted = 0
    updated = 0
    hsk_en_updated = 0

    with sqlite3.connect(DB_PATH) as conn:
        cols = {r[1] for r in conn.execute("PRAGMA table_info(vocab)").fetchall()}
        if "meaning_en" not in cols:
            conn.execute("ALTER TABLE vocab ADD COLUMN meaning_en TEXT DEFAULT ''")

        # 1. Backfill meaning_en for HSK 1-4 from cache
        if HSK_CACHE.exists():
            with open(HSK_CACHE, "r", encoding="utf-8") as f:
                hsk_items = json.load(f)
            en_map = {item["hanzi"]: item.get("meaning_en", "") for item in hsk_items if item.get("meaning_en")}
            for hanzi, en in en_map.items():
                cur = conn.execute(
                    "UPDATE vocab SET meaning_en = ? WHERE hanzi = ? AND (meaning_en IS NULL OR meaning_en = '')",
                    (en, hanzi),
                )
                hsk_en_updated += cur.rowcount

        # 2. Upsert specialized words
        existing = {r[1]: r[0] for r in conn.execute("SELECT id, hanzi FROM vocab").fetchall()}

        for hanzi, pinyin, meaning, meaning_en, tag, example, note in SPECIALIZED_WORDS:
            if hanzi in existing:
                row_id = existing[hanzi]
                conn.execute(
                    """
                    UPDATE vocab
                    SET pinyin = ?, meaning = ?, meaning_en = ?, tag = ?, example = ?, note = ?, updated_at = ?
                    WHERE id = ?
                    """,
                    (pinyin, meaning, meaning_en, tag, example, note, now, row_id),
                )
                updated += 1
            else:
                conn.execute(
                    """
                    INSERT INTO vocab (hanzi, pinyin, meaning, meaning_en, example, note, tag, created_at, updated_at)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (hanzi, pinyin, meaning, meaning_en, example, note, tag, now, now),
                )
                inserted += 1

        conn.commit()
        counts = conn.execute(
            "SELECT tag, COUNT(*) FROM vocab GROUP BY tag ORDER BY tag"
        ).fetchall()

    print(f"Hoan tat! Them moi chuyen nganh: {inserted}, Cap nhat chuyen nganh: {updated}, Bo sung tieng Anh HSK: {hsk_en_updated}")
    print(f"Tong so tu chuyen nganh trong script: {len(SPECIALIZED_WORDS)}")
    for tag, cnt in counts:
        print(f"  - {tag}: {cnt} tu")


if __name__ == "__main__":
    main()
