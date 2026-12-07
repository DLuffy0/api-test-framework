"""商品模块边界与异常用例

覆盖三类标准：
- 异常入参：缺必填字段、负价格、价格类型非法
- 边界值：价格下边界、折扣上下边界及越界
- 幂等性：重复删除同一资源的响应契约

依据公开接口契约与 Mock 的参数校验规则编写，不依赖内部实现细节。
"""
import allure

from common.config_util import ENV_CONFIG
from common.http_util import send_request

BASE_URL = ENV_CONFIG["base_url"]
TIMEOUT = ENV_CONFIG["timeout"]


@allure.feature("商品模块")
@allure.story("异常入参-缺少必填字段")
def test_create_product_missing_name():
    """缺少 name 时接口应拒绝，而不是写入空名称记录"""
    with allure.step("构造缺少 name 的请求体"):
        payload = {"price": 59.9}
        allure.attach(str(payload), "请求参数", allure.attachment_type.JSON)

    with allure.step("发送 POST 请求"):
        resp = send_request("POST", f"{BASE_URL}/products", json_data=payload, timeout=TIMEOUT)
        allure.attach(resp.text, "响应结果", allure.attachment_type.JSON)

    with allure.step("校验返回 400"):
        assert resp.status_code == 400


@allure.feature("商品模块")
@allure.story("异常入参-价格为负数")
def test_create_product_negative_price():
    """价格为负违反业务约束，应被拒绝"""
    with allure.step("构造负价格请求体"):
        payload = {"name": "负价商品", "price": -1.0}
        allure.attach(str(payload), "请求参数", allure.attachment_type.JSON)

    with allure.step("发送 POST 请求"):
        resp = send_request("POST", f"{BASE_URL}/products", json_data=payload, timeout=TIMEOUT)
        allure.attach(resp.text, "响应结果", allure.attachment_type.JSON)

    with allure.step("校验返回 400"):
        assert resp.status_code == 400


@allure.feature("商品模块")
@allure.story("异常入参-价格类型非法")
def test_create_product_price_wrong_type():
    """价格传入字符串属于类型错误，应被拒绝"""
    with allure.step("构造字符串价格请求体"):
        payload = {"name": "类型错误商品", "price": "99.9"}
        allure.attach(str(payload), "请求参数", allure.attachment_type.JSON)

    with allure.step("发送 POST 请求"):
        resp = send_request("POST", f"{BASE_URL}/products", json_data=payload, timeout=TIMEOUT)
        allure.attach(resp.text, "响应结果", allure.attachment_type.JSON)

    with allure.step("校验返回 400"):
        assert resp.status_code == 400


@allure.feature("商品模块")
@allure.story("边界值-价格下边界为 0")
def test_create_product_zero_price():
    """0 是价格的合法下边界，应创建成功且原值落库"""
    with allure.step("构造价格为 0 的请求体"):
        payload = {"name": "零元商品", "price": 0}
        allure.attach(str(payload), "请求参数", allure.attachment_type.JSON)

    with allure.step("发送 POST 请求"):
        resp = send_request("POST", f"{BASE_URL}/products", json_data=payload, timeout=TIMEOUT)
        allure.attach(resp.text, "响应结果", allure.attachment_type.JSON)

    with allure.step("校验创建成功且价格保持为 0"):
        assert resp.status_code == 201
        product_id = resp.json()["id"]
        assert resp.json()["price"] == 0
        send_request("DELETE", f"{BASE_URL}/products/{product_id}", timeout=TIMEOUT)


@allure.feature("商品模块")
@allure.story("边界值-折扣下边界为 0")
def test_create_product_discount_zero():
    """折扣 0 表示不打折，是合法下边界"""
    with allure.step("构造折扣为 0 的请求体"):
        payload = {"name": "无折扣商品", "price": 88.0, "discount": 0.0}
        allure.attach(str(payload), "请求参数", allure.attachment_type.JSON)

    with allure.step("发送 POST 请求"):
        resp = send_request("POST", f"{BASE_URL}/products", json_data=payload, timeout=TIMEOUT)
        allure.attach(resp.text, "响应结果", allure.attachment_type.JSON)

    with allure.step("校验创建成功且折扣为 0"):
        assert resp.status_code == 201
        assert resp.json()["discount"] == 0.0
        send_request("DELETE", f"{BASE_URL}/products/{resp.json()['id']}", timeout=TIMEOUT)


@allure.feature("商品模块")
@allure.story("边界值-折扣上边界为 1")
def test_create_product_discount_full():
    """折扣 1 表示全免，是合法上边界"""
    with allure.step("构造折扣为 1 的请求体"):
        payload = {"name": "全折扣商品", "price": 50.0, "discount": 1.0}
        allure.attach(str(payload), "请求参数", allure.attachment_type.JSON)

    with allure.step("发送 POST 请求"):
        resp = send_request("POST", f"{BASE_URL}/products", json_data=payload, timeout=TIMEOUT)
        allure.attach(resp.text, "响应结果", allure.attachment_type.JSON)

    with allure.step("校验创建成功且折扣为 1"):
        assert resp.status_code == 201
        assert resp.json()["discount"] == 1.0
        send_request("DELETE", f"{BASE_URL}/products/{resp.json()['id']}", timeout=TIMEOUT)


@allure.feature("商品模块")
@allure.story("边界值-折扣越界")
def test_create_product_discount_out_of_range():
    """折扣超过 1 违反取值区间，应被拒绝"""
    with allure.step("构造折扣 1.01 的请求体"):
        payload = {"name": "越界折扣商品", "price": 60.0, "discount": 1.01}
        allure.attach(str(payload), "请求参数", allure.attachment_type.JSON)

    with allure.step("发送 POST 请求"):
        resp = send_request("POST", f"{BASE_URL}/products", json_data=payload, timeout=TIMEOUT)
        allure.attach(resp.text, "响应结果", allure.attachment_type.JSON)

    with allure.step("校验返回 400"):
        assert resp.status_code == 400


@allure.feature("商品模块")
@allure.story("幂等性-重复删除同一商品")
def test_delete_product_twice():
    """同一资源重复删除：首次成功，再次应明确告知不存在"""
    with allure.step("前置：创建待删除商品"):
        create_resp = send_request(
            "POST", f"{BASE_URL}/products",
            json_data={"name": "重复删除商品", "price": 12.0},
            timeout=TIMEOUT,
        )
        assert create_resp.status_code == 201
        product_id = create_resp.json()["id"]
        allure.attach(f"商品ID: {product_id}", "前置数据")

    with allure.step("第一次删除，预期成功"):
        first = send_request("DELETE", f"{BASE_URL}/products/{product_id}", timeout=TIMEOUT)
        allure.attach(str(first.status_code), "首次删除状态码")
        assert first.status_code == 200

    with allure.step("第二次删除，预期告知资源不存在"):
        second = send_request("DELETE", f"{BASE_URL}/products/{product_id}", timeout=TIMEOUT)
        allure.attach(str(second.status_code), "二次删除状态码")
        assert second.status_code == 404
