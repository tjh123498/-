import sys
import os
import subprocess

# === 👇 你在这里指定虚拟环境的绝对路径或相对路径 ===
VENV_PATH = ".venv"   # 示例：当前目录下的 my_venv 文件夹
# VENV_PATH = "/home/user/project/.venv"  # 也可以是绝对路径
# ===============================================

def _switch_to_venv_if_needed():
    # 标准化路径
    venv_dir = os.path.abspath(VENV_PATH)
    
    # 构建虚拟环境中的 Python 可执行文件路径
    if sys.platform == "win32":
        venv_python = os.path.join(venv_dir, "Scripts", "python.exe")
    else:
        venv_python = os.path.join(venv_dir, "bin", "python")
    
    # 检查虚拟环境是否存在
    if not os.path.exists(venv_python):
        raise FileNotFoundError(f"指定的虚拟环境不存在: {venv_python}")
    
    current_python = os.path.abspath(sys.executable)
    target_python = os.path.abspath(venv_python)
    
    # 如果当前不是用 venv 的 Python 运行的，则重新执行
    if current_python != target_python:
        print(f" 自动切换到虚拟环境: {venv_dir}")
        result = subprocess.run([target_python, __file__] + sys.argv[1:])
        sys.exit(result.returncode)

# ⚡ 执行切换检查（必须放在所有业务 import 之前！）
_switch_to_venv_if_needed()

import csv
import os
import re
import time
from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.edge.service import Service
from selenium.webdriver.edge.options import Options
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.common.exceptions import TimeoutException, NoSuchElementException
from selenium.webdriver.common.action_chains import ActionChains
import random

# ==================== 进程清理 ====================
def cleanup_processes():
    os.system("taskkill /F /IM msedgedriver.exe /T >nul 2>&1")

# ==================== 数据提取核心函数 ====================
def extract_product_data(driver, items, seen_signatures, target_url):
    """使用精准CSS选择器提取商品信息"""
    csv_path = os.path.abspath('taobao_hot_items.csv')
    success_count = 0
    
    # 如果是第一次调用，创建CSV文件；否则追加到现有文件
    file_mode = 'w' if len(seen_signatures) == 0 else 'a'
    with open(csv_path, mode=file_mode, newline='', encoding='utf-8') as file:
        writer = csv.writer(file)
        if file_mode == 'w':
            writer.writerow(['商品名称', '商品价格', '佣金率', '佣金', '销量', '直播价', '标签信息', '约赚', '商品图片URL'])
        
        for index, item in enumerate(items, 1):
            try:
                # === 提取商品名称 ===
                try:
                    title_elem = item.find_element(By.CSS_SELECTOR, '.ttd-busi-item-card-normal-title')
                    title = title_elem.text.strip()
                except:
                    continue  # 如果标题提取失败，跳过该商品
                
                # === 提取直播价 ===
                try:
                    live_price_elem = item.find_element(By.CSS_SELECTOR, '.ttd-busi-item-card-normal-price-value')
                    live_price = live_price_elem.text.strip()
                    price = live_price  # 使用直播价作为价格
                except:
                    continue  # 如果直播价提取失败，跳过该商品
                
                # === 提取销量 ===
                try:
                    sales_elem = item.find_element(By.CSS_SELECTOR, '.ttd-busi-item-card-normal-sale-value-num')
                    sales = sales_elem.text.strip()
                except:
                    sales = "销量未获取"
                
                # === 提取约赚（预估收益） ===
                try:
                    fee_value_elem = item.find_element(By.CSS_SELECTOR, '.ttd-busi-item-card-normal-fee-value .integral')
                    fee_text = fee_value_elem.text.strip()
                    # 处理"59\n.85" → "59.85"
                    fee_parts = fee_text.split('\n')
                    if len(fee_parts) == 2:
                        fee_amount = fee_parts[0] + fee_parts[1]
                    else:
                        fee_amount = ''.join(fee_parts)
                except:
                    fee_amount = "约赚未获取"
                
                # === 提取佣金率 ===
                try:
                    commission_rate_elem = item.find_element(By.CSS_SELECTOR, '.ttd-busi-item-card-normal-commission-value')
                    commission_rate = commission_rate_elem.text.strip()
                except:
                    commission_rate = "佣金率未获取"
                
                # === 提取标签信息 ===
                try:
                    tags = []
                    tag_elems = item.find_elements(By.CSS_SELECTOR, '.ttd-busi-item-card-normal-tag')
                    for tag in tag_elems:
                        tags.append(tag.text.strip())
                    tags_str = ','.join(tags) if tags else "无标签"
                except:
                    tags_str = "无标签"
                
                # === 提取商品图片URL - 优化版 ===
                image_url = "图片URL未获取"
                try:
                    # 尝试多种方式查找图片元素
                    pic_selectors = [
                        '.ttd-busi-item-card-normal-pic',  # 原始选择器
                        '.item-pic',  # 可能的通用选择器
                        '.product-pic',  # 可能的通用选择器
                        '.goods-pic',  # 可能的通用选择器
                        '.pic',  # 可能的通用选择器
                        '.image',  # 可能的通用选择器
                        '[class*="pic"]',  # 包含pic的类
                        '[class*="img"]',  # 包含img的类
                        '[class*="image"]',  # 包含image的类
                        '[class*="thumb"]',  # 包含thumb的类
                        '.item-card .pic',  # 组合选择器
                        '.item-card .image',  # 组合选择器
                        '.product-card .pic',  # 组合选择器
                        '.product-card .image',  # 组合选择器
                        '[class*="card"] [class*="pic"]',  # 卡片内图片选择器
                        '[class*="card"] [class*="img"]',  # 卡片内图片选择器
                        '[class*="card"] [class*="image"]'  # 卡片内图片选择器
                    ]
                    
                    pic_elem = None
                    for selector in pic_selectors:
                        try:
                            pic_elem = item.find_element(By.CSS_SELECTOR, selector)
                            if pic_elem:
                                break
                        except:
                            continue
                    
                    if pic_elem:
                        # 获取style属性
                        style = pic_elem.get_attribute('style')
                        
                        # 检查是否包含背景图片
                        if style and 'background-image' in style.lower():
                            # 尝试多种正则表达式匹配
                            url_match = None
                            # 正则1: 标准格式
                            url_match = re.search(r'background-image:\s*url\s*\(\s*["\']?([^"\']*?)["\']?\s*\)', style, re.IGNORECASE | re.DOTALL)
                            if not url_match:
                                # 正则2: HTML实体格式
                                url_match = re.search(r'background-image:\s*url\s*\(\s*&quot;([^&]*?)&quot;\s*\)', style, re.IGNORECASE | re.DOTALL)
                            
                            if url_match:
                                raw_url = url_match.group(1).strip()
                                
                                # 检查是否符合淘宝商品图片特征
                                if (raw_url.startswith('//img.alicdn.com') or 
                                    raw_url.startswith('http://img.alicdn.com') or 
                                    raw_url.startswith('https://img.alicdn.com')):
                                    # 检查是否符合格式要求
                                    if ('item_pic.jpg' in raw_url.lower() and 'imgextra' in raw_url.lower()) or \
                                       ('O1CN01' in raw_url and re.search(r'_!!\d+\.jpg', raw_url)) or \
                                       ('O1CN01' in raw_url and re.search(r'_!!\d+\.png', raw_url)) or \
                                       ('_!!' in raw_url and re.search(r'\d+\.jpg', raw_url)) or \
                                       ('_!!' in raw_url and re.search(r'\d+\.png', raw_url)):
                                        image_url = raw_url
                                    else:
                                        # 如果不匹配特定格式，但包含alicdn.com，也保留
                                        image_url = raw_url
                        else:
                            # 如果style中没有背景图片，尝试查找img标签
                            try:
                                img_elem = pic_elem.find_element(By.TAG_NAME, 'img')
                                img_src = img_elem.get_attribute('src')
                                if img_src and ('alicdn.com' in img_src):
                                    image_url = img_src
                            except:
                                pass
                    else:
                        # 如果通过CSS选择器找不到，尝试查找整个商品项中的图片
                        img_selectors = [
                            'img',
                            '[src*="alicdn.com"]',
                            '[src*="img.alicdn.com"]',
                            '[data-src*="alicdn.com"]',
                            '[data-original*="alicdn.com"]',
                            '[class*="img"] img',
                            '[class*="pic"] img',
                            '.image img'
                        ]
                        
                        for img_selector in img_selectors:
                            try:
                                img_elem = item.find_element(By.CSS_SELECTOR, img_selector)
                                img_src = img_elem.get_attribute('src')
                                if not img_src:
                                    img_src = img_elem.get_attribute('data-src')
                                if not img_src:
                                    img_src = img_elem.get_attribute('data-original')
                                
                                if img_src and ('alicdn.com' in img_src):
                                    # 检查是否符合格式要求
                                    if ('item_pic.jpg' in img_src.lower() and 'imgextra' in img_src.lower()) or \
                                       ('O1CN01' in img_src and re.search(r'_!!\d+\.jpg', img_src)) or \
                                       ('O1CN01' in img_src and re.search(r'_!!\d+\.png', img_src)) or \
                                       ('_!!' in img_src and re.search(r'\d+\.jpg', img_src)) or \
                                       ('_!!' in img_src and re.search(r'\d+\.png', img_src)):
                                        image_url = img_src
                                        break
                                    else:
                                        # 如果不匹配特定格式，但包含alicdn.com，也保留
                                        image_url = img_src
                                        break
                            except:
                                continue
                except:
                    pass  # 如果图片提取失败，继续处理下一个商品
                
                # === 计算佣金 ===
                try:
                    price_num = float(live_price.replace('¥', '').replace(',', ''))
                    rate = float(commission_rate.strip('%').replace('%', '')) / 100
                    commission = round(price_num * rate, 2)
                    commission = f"¥{commission}"
                except:
                    commission = "佣金未计算"
                
                # 严格过滤：排除非商品信息
                if should_filter_out(title, price, commission_rate, commission, sales, live_price):
                    continue
                
                # 创建商品签名（标题+价格数字部分），用于更精确的去重
                price_numeric = re.sub(r'[^\d.]', '', price)  # 提取价格数字部分
                signature = f"{title.strip()}_{price_numeric}"  # 结合标题和价格数字
                
                # 检查是否已存在相同签名的商品
                if signature in seen_signatures:
                    continue
                
                # 将商品添加到已提取列表
                product_data = [title, price, commission_rate, commission, sales, live_price, tags_str, fee_amount, image_url]
                seen_signatures.add(signature)
                
                # 写入CSV
                writer.writerow(product_data)
                success_count += 1
                
            except Exception as e:
                print(f"处理商品时出错: {str(e)}")
                continue  # 出错时跳过该商品，继续下一个
        
    return success_count

def should_filter_out(title, price, commission_rate, commission, sales, live_price):
    """严格过滤非商品信息"""
    # 强化：过滤掉标题以百分比结尾且非常短的情况 (例如 "加至\n17.5%")
    stripped_title = title.strip()
    if stripped_title.endswith('%') and len(stripped_title) < 20:
        # 进一步检查是否符合 "加至 X%" 或 "提至 X%" 的模式
        if re.search(r'(加至|提至)\s*\d+\.?\d*%', stripped_title):
             return True

    # 检查标题长度是否过短（可能是分类标题而非商品）
    if len(title.strip()) < 5:
        return True
    
    return False

def find_items_intelligently(driver):
    """使用多种策略查找商品元素"""
    # 策略1: 原始选择器
    items = []
    primary_selector = '.ttd-busi-item-card-normal-info'
    try:
        items = driver.find_elements(By.CSS_SELECTOR, primary_selector)
        if items:
            return items
    except:
        pass
    
    # 策略2: 通用商品选择器
    general_selectors = [
        '[class*="item"]',
        '[class*="product"]',
        '[class*="goods"]',
        '[class*="card"]',
        '.list-item',
        '.grid-item',
        '.item-container'
    ]
    
    for selector in general_selectors:
        try:
            potential_items = driver.find_elements(By.CSS_SELECTOR, selector)
            # 验证这些元素是否包含价格信息
            valid_items = []
            for item in potential_items:
                try:
                    # 检查元素是否包含价格符号
                    item_text = item.text
                    if '¥' in item_text or '￥' in item_text:
                        valid_items.append(item)
                except:
                    continue
            if valid_items:
                return valid_items
        except:
            continue
    
    # 策略3: 使用XPath查找包含价格符号的元素
    try:
        xpath_items = driver.find_elements(By.XPATH, "//div[contains(@class, 'item') or contains(@class, 'product') or contains(@class, 'goods')][.//text()[contains(., '¥') or contains(., '￥')]]")
        if xpath_items:
            return xpath_items
    except:
        pass
    
    return []

# ==================== 分离滚动条处理策略 ====================
def handle_separate_scrollbars(driver):
    """处理分离滚动条视觉显示与滚动功能"""
    # 策略1: 查找并操作视觉滚动条
    try:
        # 查找可能的滚动条元素
        scroll_elements = driver.find_elements(By.CSS_SELECTOR, 
            '.scrollbar, .custom-scrollbar, .scroll-handle, .scroll-thumb, .thumb, [class*="scrollbar"], [class*="scroll"], [class*="thumb"], [class*="track"]')
        
        for scroll_element in scroll_elements:
            try:
                # 尝试拖动滚动条滑块到底部
                actions = ActionChains(driver)
                for _ in range(3):
                    actions.drag_and_drop_by_offset(scroll_element, 0, 5000).perform()
                    time.sleep(1)
                break
            except:
                # 如果拖动失败，尝试点击滚动条轨道
                try:
                    driver.execute_script("arguments[0].click();", scroll_element)
                    time.sleep(2)
                except:
                    continue
    except:
        pass
    
    # 策略2: 查找可能的实际滚动容器并滚动
    try:
        scroll_containers = driver.find_elements(By.CSS_SELECTOR, 
            '.scroll-container, [style*="overflow"], [style*="scroll"], .content-wrapper, .main-content, .list-content, [class*="scroll"], [class*="content"], [class*="list"]')
        
        for container in scroll_containers:
            try:
                # 获取容器的高度和滚动范围
                scroll_height = driver.execute_script("return arguments[0].scrollHeight;", container)
                client_height = driver.execute_script("return arguments[0].clientHeight;", container)
                
                if scroll_height > client_height:
                    # 容器确实需要滚动，滚动到1000%位置
                    for _ in range(3):
                        driver.execute_script("arguments[0].scrollTop = arguments[0].scrollHeight * 1000;", container)
                        time.sleep(1)
                    break
            except:
                continue
    except:
        pass
    '''
    # 策略3: 如果没有找到特定容器，使用JavaScript滚动页面
    driver.execute_script("window.scrollTo(0, document.body.scrollHeight+10000000);")
    time.sleep(3)
    driver.execute_script("window.scrollTo(0, document.body.scrollHeight+10000000);")
    time.sleep(3)
     '''

# ==================== 深度挖掘页面函数 ====================
def deep_crawl_with_separate_scrollbars(driver, target_count=450):
    """处理分离滚动条的深度挖掘"""
    seen_signatures = set()  # 全局去重集合
    target_url = "https://hot.taobao.com/hw/union/hw-alliance/tbla-items-center"
    
    # 导航到目标页面
    driver.get(target_url)
    
    # 等待页面加载
    wait = WebDriverWait(driver, 40)
    wait.until(lambda d: d.execute_script("return document.readyState") == "complete")
    
    # 检查当前页面URL是否正确
    current_url = driver.current_url
    if current_url != target_url and not current_url.startswith(target_url):
        driver.get(target_url)
        time.sleep(3)
    
    print("开始处理分离滚动条数据采集，目标450个商品...")
    
    # 第一次深度挖掘
    items = find_items_intelligently(driver)
    if items:
        count = extract_product_data(driver, items, seen_signatures, target_url)
        print(f"初始轮次获取 {count} 个商品")
    
    # 持续采集直到达到目标数量
    attempts = 0
    max_attempts = 40  # 增加尝试次数
    while len(seen_signatures) < target_count and attempts < max_attempts:
        attempts += 1
        
        print(f"正在进行第 {attempts} 轮数据采集，当前已获取 {len(seen_signatures)} 个商品...")
        
        # 使用分离滚动条处理策略
        handle_separate_scrollbars(driver)
        
        # 重新查找商品元素
        items = find_items_intelligently(driver)
        if items:
            count = extract_product_data(driver, items, seen_signatures, target_url)
            print(f"第 {attempts} 轮成功提取 {count} 个商品")
        
        if len(seen_signatures) >= target_count:
            break

        # 每20轮刷新一次页面以获取新内容
        if attempts % 20 == 0:
            print("刷新页面以加载新内容...")
            driver.refresh()
            time.sleep(8)  # 增加等待时间
            wait.until(lambda d: d.execute_script("return document.readyState") == "complete")
    
    return len(seen_signatures)

# ==================== 主逻辑 ====================
def main():
    driver = None
    try:
        cleanup_processes()
        
        # 浏览器配置
        edge_options = Options()
        edge_options.add_argument(r"user-data-dir=C:\Users\Administrator\AppData\Local\Microsoft\Edge\ManualLoginProfile")
        edge_options.add_argument("profile-directory=Default")
        edge_options.add_argument("--enable-unsafe-swiftshader")
        edge_options.add_argument("--disable-gpu")
        edge_options.add_argument("--use-gl=swiftshader")
        edge_options.add_argument("--disable-software-rasterizer")
        edge_options.add_argument("--remote-debugging-port=9222")
        edge_options.add_argument("--no-sandbox")
        edge_options.add_argument("--disable-dev-shm-usage")
        edge_options.add_argument("--disable-blink-features=AutomationControlled")
        edge_options.add_experimental_option("excludeSwitches", ["enable-automation"])
        edge_options.add_experimental_option('useAutomationExtension', False)
        edge_options.add_argument("user-agent=Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/129.0.0.0 Safari/537.36 Edg/129.0.0.0")
        
        # 驱动初始化
        edge_driver_path = r'C:\Users\Administrator\Desktop\淘宝达人页面抓取脚本\edgedriver_win64\msedgedriver.exe'
        service = Service(edge_driver_path)
        
        driver = webdriver.Edge(service=service, options=edge_options)
        
        # 执行反检测脚本
        driver.execute_script("Object.defineProperty(navigator, 'webdriver', {get: () => undefined})")
        
        # 设置页面缩放比例为10%
        driver.execute_script("document.body.style.zoom = '0.1';")
        print("页面已缩放至0.1")
        
        # 登录流程
        driver.get("https://login.taobao.com/member/login.jhtml")
        print("\n===== 请完成以下步骤 =====")
        print("1. 在打开的浏览器中手动登录淘宝账号")
        print("2. 确保通过所有安全验证")
        print("3. 登录成功后请勿关闭浏览器")
        input("完成登录后按Enter键继续爬取...")
        
        # 验证登录状态
        driver.get("https://www.taobao.com")
        try:
            WebDriverWait(driver, 30).until(
                EC.presence_of_element_located((By.CSS_SELECTOR, ".site-nav-user, .h"))
            )
        except TimeoutException:
            print("登录失败或超时，请重新运行程序")
            return
        
        # 深度挖掘页面（分离滚动条处理）
        final_count = deep_crawl_with_separate_scrollbars(driver, target_count=450)
        
        print(f"\n爬取完成！总共获取 {final_count} 个唯一商品")
        print(f"CSV文件已保存到: {os.path.abspath('taobao_hot_items.csv')}")
        
        if final_count >= 450:
            print("✅ 成功达到商品目标！", final_count)
        else:
            print(f"⚠️  未能达到预期目标个商品，当前数量450: {final_count}")
            print("可能原因：淘宝反爬虫机制限制或页面商品数量有限")
        
    except Exception as e:
        print(f"程序发生错误: {str(e)}")
    finally:
        if driver:
            driver.quit()
        cleanup_processes()

if __name__ == "__main__":
    main()