"""
脱敏引擎单元测试
"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent))

from core.engine import DesensitizeEngine


def test_id_card():
    engine = DesensitizeEngine()
    text = "法定代表人：张三，身份证号：110101199001011234"
    result, stats = engine.desensitize_text(text)
    assert "199001011234" not in result
    assert stats['id_card'] == 1
    print(f"✓ 身份证: {result}")


def test_phone():
    engine = DesensitizeEngine()
    text = "联系电话：13812345678，备用：15987654321"
    result, stats = engine.desensitize_text(text)
    assert "12345678" not in result
    assert stats['phone'] == 2
    print(f"✓ 手机号: {result}")


def test_email():
    engine = DesensitizeEngine()
    text = "邮箱：zhangsan@example.com 或 lisi@company.cn"
    result, stats = engine.desensitize_text(text)
    assert "zhangsan" not in result
    assert stats['email'] == 2
    print(f"✓ 邮箱: {result}")


def test_company_preserve_industry():
    engine = DesensitizeEngine(preserve_industry=True)
    cases = [
        ("北京科技有限公司", "某科技公司"),
        ("上海贸易有限公司", "某贸易公司"),
        ("深圳投资集团有限公司", "某投资集团"),
        ("广州金融控股集团", "某金融公司"),
        ("某普通有限公司", "某公司"),
    ]
    for original, expected in cases:
        text, stats = engine.desensitize_text(original)
        assert text == expected, f"期望 '{expected}'，实际 '{text}'"
        print(f"✓ 公司名: {original} → {text}")


def test_company_no_industry():
    engine = DesensitizeEngine(preserve_industry=False)
    # 注：两个公司名之间用全角逗号分隔，避免「与」字被前缀吃掉
    text = "北京科技有限公司，上海贸易有限公司，共同签订了合同"
    result, stats = engine.desensitize_text(text)
    assert "北京科技" not in result
    assert "上海贸易" not in result
    assert stats['company'] == 2
    print(f"✓ 公司名（无行业）: {result}")


def test_name_context():
    engine = DesensitizeEngine()
    cases = [
        "法定代表人：张伟",
        "法人代表：李明",
        "联系人：王芳",
        "借款人：陈建国",
    ]
    for text in cases:
        result, stats = engine.desensitize_text(text)
        assert stats['name_context'] == 1
        print(f"✓ 姓名: {text} → {result}")


def test_uscc():
    engine = DesensitizeEngine()
    text = "统一社会信用代码：91110108MA01ABCD2X"
    result, stats = engine.desensitize_text(text)
    assert "MA01ABCD2X" not in result
    assert stats['uscc'] == 1
    print(f"✓ 信用代码: {result}")


def test_consistency():
    """同一原始值应始终替换为相同结果"""
    engine = DesensitizeEngine(preserve_industry=True)
    text1 = "北京科技有限公司"
    text2 = "北京科技有限公司"
    r1, _ = engine.desensitize_text(text1)
    r2, _ = engine.desensitize_text(text2)
    assert r1 == r2, "一致性替换失败"
    print(f"✓ 一致性: {text1} → {r1} (两次相同)")


def test_complex_document():
    """模拟真实财务文档脱敏"""
    engine = DesensitizeEngine(preserve_industry=True)
    doc = """
    企业基本信息
    企业名称：北京智慧科技有限公司
    统一社会信用代码：91110108MA01ABCD2X
    法定代表人：张建国
    联系电话：13812345678
    电子邮箱：zhangjg@zhihui-tech.com
    
    股东信息
    股东一：李明（身份证：110101198505152345，持股60%）
    股东二：王芳（身份证：310101199012034567，持股40%）
    
    银行账户
    开户行：中国工商银行北京分行
    账号：6222021234567890123
    """
    result, stats = engine.desensitize_text(doc)
    total = sum(stats.values())
    print(f"\n✓ 复杂文档测试：共替换 {total} 处")
    print(f"  统计: {stats}")
    print(f"  结果预览:\n{result[:400]}...")
    assert total >= 7, f"预期至少7处替换，实际{total}处"


if __name__ == '__main__':
    print("=" * 50)
    print("脱敏引擎单元测试")
    print("=" * 50)
    tests = [
        test_id_card,
        test_phone,
        test_email,
        test_company_preserve_industry,
        test_company_no_industry,
        test_name_context,
        test_uscc,
        test_consistency,
        test_complex_document,
    ]
    passed = 0
    failed = 0
    for t in tests:
        try:
            t()
            passed += 1
        except AssertionError as e:
            print(f"✗ {t.__name__}: {e}")
            failed += 1
        except Exception as e:
            print(f"✗ {t.__name__} 异常: {e}")
            failed += 1

    print("\n" + "=" * 50)
    print(f"结果：{passed} 通过，{failed} 失败")
    print("=" * 50)
