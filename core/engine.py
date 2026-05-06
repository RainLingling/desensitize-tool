"""
核心脱敏引擎 - 支持多种敏感信息识别与替换
版本：Lite（文字型文件）
"""

import re
import hashlib
from typing import Dict, Tuple, Optional

# ─────────────────────────────────────────────
# 正则模式定义
# ─────────────────────────────────────────────

# 身份证号（18位，最后一位可为X）
RE_ID_CARD = re.compile(
    r'\b([1-9]\d{5})(19|20)\d{2}(0[1-9]|1[0-2])(0[1-9]|[12]\d|3[01])\d{3}[\dXx]\b'
)

# 手机号（大陆11位）
RE_PHONE = re.compile(r'\b(1[3-9]\d)\d{4}(\d{4})\b')

# 银行卡号（16-19位纯数字，前后非数字）
RE_BANK_CARD = re.compile(r'(?<!\d)([3-9]\d{3})\s?\d{4}\s?\d{4}\s?(\d{3,7})(?!\d)')

# 统一社会信用代码（18位，字母+数字）
RE_USCC = re.compile(r'\b([0-9A-HJ-NP-RT-UW-Y]{2}\d{6})[0-9A-HJ-NP-RT-UW-Y]{10}\b')

# 邮箱
RE_EMAIL = re.compile(r'\b[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}\b')

# 公司名称（中文，包含行业关键词）
# 匹配：XXX有限公司、XXX集团、XXX股份有限公司、XXX控股等
COMPANY_SUFFIXES = (
    r'(?:集团股份有限公司|集团有限公司|股份有限公司|有限责任公司|控股有限公司|'
    r'投资有限公司|科技有限公司|贸易有限公司|实业有限公司|'
    r'集团公司|控股集团|投资集团|有限公司|'
    r'合伙企业|个人独资企业|合作社)'
)
# 行业特征词（用于保留行业信息）
INDUSTRY_KEYWORDS = {
    '科技': '某科技公司',
    '技术': '某技术公司',
    '信息': '某信息公司',
    '软件': '某软件公司',
    '网络': '某网络公司',
    '数据': '某数据公司',
    '金融': '某金融公司',
    '投资集团': '某投资集团',
    '投资': '某投资公司',
    '资产管理': '某资产公司',
    '资产': '某资产公司',
    '基金': '某基金公司',
    '证券': '某证券公司',
    '银行': '某银行',
    '保险': '某保险公司',
    '贸易': '某贸易公司',
    '商贸': '某商贸公司',
    '实业': '某实业公司',
    '工业': '某工业公司',
    '制造': '某制造公司',
    '建设': '某建设公司',
    '建筑': '某建筑公司',
    '地产': '某地产公司',
    '房地产': '某房地产公司',
    '物业': '某物业公司',
    '农业': '某农业公司',
    '医疗': '某医疗公司',
    '医药': '某医药公司',
    '生物': '某生物公司',
    '化工': '某化工公司',
    '能源': '某能源公司',
    '电力': '某电力公司',
    '物流': '某物流公司',
    '运输': '某运输公司',
    '航空': '某航空公司',
    '传媒': '某传媒公司',
    '文化': '某文化公司',
    '教育': '某教育公司',
    '餐饮': '某餐饮公司',
    '食品': '某食品公司',
    '零售': '某零售公司',
    '超市': '某超市',
    '控股': '某控股集团',
    '集团': '某集团',
}

# 公司名前缀：2-20个中文/字母/数字/括号字符（贪婪，确保匹配最长后缀）
_COMPANY_PREFIX = r'[\u4e00-\u9fa5A-Za-z0-9\uff08\uff09\(\)\xb7\u2022]{2,20}'
RE_COMPANY = re.compile(
    _COMPANY_PREFIX + COMPANY_SUFFIXES,
    re.UNICODE
)

# 法人/自然人姓名（上下文触发式）
# 触发词后跟中文姓名（2-4字）
NAME_TRIGGERS = [
    r'法定代表人[：:]\s*',
    r'法人代表[：:]\s*',
    r'负责人[：:]\s*',
    r'经办人[：:]\s*',
    r'联系人[：:]\s*',
    r'姓名[：:]\s*',
    r'申请人[：:]\s*',
    r'借款人[：:]\s*',
    r'担保人[：:]\s*',
    r'保证人[：:]\s*',
    r'股东[：:]\s*',
]
RE_NAME_CONTEXT = re.compile(
    r'(' + '|'.join(NAME_TRIGGERS) + r')([\u4e00-\u9fa5]{2,4})'
)

# 独立姓名（常见百家姓开头，2-4字中文）—— 谨慎使用，避免误伤
COMMON_SURNAMES = (
    '赵钱孙李周吴郑王冯陈褚卫蒋沈韩杨朱秦尤许何吕施张孔曹严华金魏陶姜'
    '戚谢邹喻柏水窦章云苏潘葛奚范彭郎鲁韦昌马苗凤花方俞任袁柳酆鲍史唐'
    '费廉岑薛雷贺倪汤滕殷罗毕郝邬安常乐于时傅皮卞齐康伍余元卜顾孟平黄'
    '和穆萧尹姚邵湛汪祁毛禹狄米贝明臧计伏成戴谈宋茅庞熊纪舒屈项祝董梁'
    '杜阮蓝闵席季麻强贾路娄危江童颜郭梅盛林刁钟徐邱骆高夏蔡田樊胡凌霍'
    '虞万支柯咎管卢莫经房裘缪干解应宗丁宣贲邓郁单杭洪包诸左石崔吉钮龚'
    '程嵇邢滑裴陆荣翁荀羊於惠甄麴家封芮羿储靳汲邴糜松井段富巫乌焦巴弓'
    '牧隗山谷车侯宓蓬全郗班仰秋仲伊宫宁仇栾暴甘钭厉戎祖武符刘景詹束龙'
    '叶幸司韶郜黎蓟薄印宿白怀蒲邰从鄂索咸籍赖卓蔺屠蒙池乔阴郁胥能苍双'
    '闻莘党翟谭贡劳逄姬申扶堵冉宰郦雍却璩桑桂濮牛寿通边扈燕'
    '冀郏浦尚农温别庄晏柴瞿阎充慕连茹习宦艾鱼容向古易慎戈廖庾终暨居衡步'
    '都耿满弘匡国文寇广禄阙东欧殳沃利蔚越夔隆师巩厍聂晁勾敖融冷訾辛阚那'
    '简饶空曾毋沙乜养鞠须丰巢关蒯相查后荆红游竺权逯盖益桓公万俟司马上官'
    '欧阳夏侯诸葛闻人东方赫连皇甫尉迟公羊澹台公冶宗政濮阳淳于单于太叔申屠'
    '公孙仲孙轩辕令狐钟离宇文长孙慕容鲜于闾丘司徒司空亓官司寇仉督子颛孙端木'
)

RE_STANDALONE_NAME = re.compile(
    r'(?<![^\s，。、；：！？\n\r（【《])([' + COMMON_SURNAMES[:50] + r'][^\s，。、；：！？\n\r（【《]{1,3})(?=[^\u4e00-\u9fa5]|$)'
)


# ─────────────────────────────────────────────
# 脱敏引擎类
# ─────────────────────────────────────────────

class DesensitizeEngine:
    """
    核心脱敏引擎
    - preserve_industry: 是否保留行业特征（True=某科技公司，False=某公司）
    - mask_char: 遮蔽字符
    - stats: 统计各类型替换次数
    """

    def __init__(self, preserve_industry: bool = True, mask_char: str = '*'):
        self.preserve_industry = preserve_industry
        self.mask_char = mask_char
        self.stats: Dict[str, int] = {
            'id_card': 0,
            'phone': 0,
            'bank_card': 0,
            'uscc': 0,
            'email': 0,
            'company': 0,
            'name_context': 0,
        }
        # 一致性映射：同一原始值始终替换为同一脱敏值
        self._company_map: Dict[str, str] = {}
        self._name_map: Dict[str, str] = {}

    def reset_stats(self):
        for k in self.stats:
            self.stats[k] = 0
        self._company_map.clear()
        self._name_map.clear()

    def _get_company_replacement(self, original: str) -> str:
        """根据公司名推断行业特征，生成一致性替换词"""
        if original in self._company_map:
            return self._company_map[original]

        if self.preserve_industry:
            replacement = '某公司'
            # 按关键词长度降序匹配，避免短词优先（如"投资"先于"投资集团"）
            sorted_keywords = sorted(INDUSTRY_KEYWORDS.keys(), key=len, reverse=True)
            for keyword in sorted_keywords:
                if keyword in original:
                    replacement = INDUSTRY_KEYWORDS[keyword]
                    break
            # 兜底：纯集团后缀
            if replacement == '某公司' and '集团' in original:
                replacement = '某集团'
        else:
            replacement = '某公司'

        self._company_map[original] = replacement
        return replacement

    def _get_name_replacement(self, name: str) -> str:
        """生成一致性姓名替换（张某某）"""
        if name in self._name_map:
            return self._name_map[name]
        # 保留姓氏首字
        surname = name[0] if name else '某'
        replacement = surname + '某' * (len(name) - 1) if len(name) > 1 else '某某'
        self._name_map[name] = replacement
        return replacement

    def desensitize_text(self, text: str) -> Tuple[str, Dict[str, int]]:
        """
        对文本字符串执行全量脱敏
        返回 (脱敏后文本, 本次统计)
        """
        local_stats: Dict[str, int] = {k: 0 for k in self.stats}

        # 1. 身份证号（优先级最高，避免被手机号误匹配）
        def replace_id(m):
            local_stats['id_card'] += 1
            self.stats['id_card'] += 1
            s = m.group(0)
            return s[:6] + self.mask_char * 8 + s[-4:]
        text = RE_ID_CARD.sub(replace_id, text)

        # 2. 统一社会信用代码
        def replace_uscc(m):
            local_stats['uscc'] += 1
            self.stats['uscc'] += 1
            s = m.group(0)
            return s[:4] + self.mask_char * 10 + s[-4:]
        text = RE_USCC.sub(replace_uscc, text)

        # 3. 手机号
        def replace_phone(m):
            local_stats['phone'] += 1
            self.stats['phone'] += 1
            return m.group(1) + self.mask_char * 4 + m.group(2)
        text = RE_PHONE.sub(replace_phone, text)

        # 4. 银行卡号
        def replace_bank(m):
            local_stats['bank_card'] += 1
            self.stats['bank_card'] += 1
            s = m.group(0).replace(' ', '')
            return s[:4] + self.mask_char * (len(s) - 8) + s[-4:]
        text = RE_BANK_CARD.sub(replace_bank, text)

        # 5. 邮箱
        def replace_email(m):
            local_stats['email'] += 1
            self.stats['email'] += 1
            parts = m.group(0).split('@')
            user = parts[0]
            domain = parts[1] if len(parts) > 1 else ''
            masked_user = user[0] + self.mask_char * (len(user) - 1) if len(user) > 1 else self.mask_char
            return masked_user + '@' + domain
        text = RE_EMAIL.sub(replace_email, text)

        # 6. 公司名称
        def replace_company(m):
            local_stats['company'] += 1
            self.stats['company'] += 1
            return self._get_company_replacement(m.group(0))
        text = RE_COMPANY.sub(replace_company, text)

        # 7. 上下文触发姓名
        def replace_name_context(m):
            local_stats['name_context'] += 1
            self.stats['name_context'] += 1
            trigger = m.group(1)
            name = m.group(2)
            return trigger + self._get_name_replacement(name)
        text = RE_NAME_CONTEXT.sub(replace_name_context, text)

        return text, local_stats

    def get_summary(self) -> str:
        """返回统计摘要字符串"""
        lines = ['脱敏统计：']
        label_map = {
            'id_card': '身份证号',
            'phone': '手机号',
            'bank_card': '银行卡号',
            'uscc': '统一社会信用代码',
            'email': '邮箱地址',
            'company': '公司名称',
            'name_context': '人员姓名',
        }
        total = 0
        for k, v in self.stats.items():
            if v > 0:
                lines.append(f'  · {label_map.get(k, k)}: {v} 处')
                total += v
        lines.append(f'  合计替换: {total} 处')
        return '\n'.join(lines)
