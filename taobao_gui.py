import sys
import os
import subprocess
import csv
import re
import time
import threading
from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.edge.service import Service
from selenium.webdriver.edge.options import Options
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.common.exceptions import TimeoutException, NoSuchElementException
from selenium.webdriver.common.action_chains import ActionChains
import random
import tkinter as tk
from tkinter import ttk, messagebox

# === 👇 你在这里指定虚拟环境的绝对路径或相对路径 ===
VENV_PATH = ".venv"   # 示例：当前目录下的 my_venv 文件夹
# VENV_PATH = "/home/user/project/.venv"  # 也可以是绝对路径
# ===============================================

def _switch_to_venv_if_needed():
    # 标准化路径
    venv_dir = os.path.abspath(VENV_PATH)
    
    # 构建虚拟环境中的 Python 可执行 文件路径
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

# ==================== 进程清理 ====================
def cleanup_processes():
    os.system("taskkill /F /IM msedgedriver.exe /T >nul 2>&1")

class TaobaoGUI:
    def __init__(self, root):
        self.root = root
        self.root.title("淘宝联盟商品爬取工具")
        self.root.geometry("800x600")
        
        # 初始化变量
        self.driver = None
        self.is_crawling = False
        self.target_count = 450
        self.seen_signatures = set()
        self.csv_path = os.path.abspath('taobao_hot_items.csv')
        
        # 分类数据结构 - 大类包含小类
        self.categories = {
            "美容美妆/个护清洁/母婴用品": [
                "美容美妆", 
                "个护清洁", 
                "母婴用品"
            ],
            "服饰/手表眼镜/箱包皮具/珠宝": [
                "服饰", 
                "手表眼镜", 
                "箱包皮具/珠宝"
            ],
            "生鲜/粮油副食/零食饮品/健康": [
                "生鲜", 
                "粮油副食", 
                "零食饮品/健康"
            ],
            "3C数码/大家电/生活电器": [
                "3C数码", 
                "大家电", 
                "生活电器"
            ],
            "家居百货/厨房用具/家装": [
                "家居百货", 
                "厨房用具", 
                "家装"
            ],
            "运动服鞋/户外装备": [
                "运动服鞋", 
                "户外装备", 
                "运动配件"
            ],
            "汽车/玩具/鲜花园艺/宠物": [
                "汽车/玩具", 
                "鲜花园艺", 
                "宠物"
            ],
            "本地生活/图画音像/教育培训": [
                "本地生活", 
                "图画音像", 
                "教育培训"
            ]
        }
        
        # 选择状态
        self.selected_main_category = None
        self.selected_sub_category = None
        
        # 创建GUI组件
        self.setup_gui()

    def setup_gui(self):
        """设置GUI界面"""
        # 主容器
        main_frame = ttk.Frame(self.root, padding="10")
        main_frame.pack(fill=tk.BOTH, expand=True)
        
        # 标题
        title_label = ttk.Label(main_frame, text="淘宝联盟商品爬取工具", font=("Arial", 16, "bold"))
        title_label.pack(pady=(0, 20))
        
        # 分类选择区域
        category_frame = ttk.LabelFrame(main_frame, text="分类选择", padding="10")
        category_frame.pack(fill=tk.X, pady=(0, 10))
        
        # 大类选择
        ttk.Label(category_frame, text="大类选择:").pack(anchor=tk.W)
        self.main_category_var = tk.StringVar(value="请选择大类...")
        self.main_category_combo = ttk.Combobox(
            category_frame,
            textvariable=self.main_category_var,
            values=list(self.categories.keys()),
            state="readonly",
            width=40
        )
        self.main_category_combo.pack(pady=(5, 10))
        self.main_category_combo.bind("<<ComboboxSelected>>", self.on_main_category_select)
        
        # 小类选择
        ttk.Label(category_frame, text="小类选择:").pack(anchor=tk.W)
        self.sub_category_var = tk.StringVar(value="请先选择大类")
        self.sub_category_combo = ttk.Combobox(
            category_frame,
            textvariable=self.sub_category_var,
            values=[],
            state="disabled",
            width=40
        )
        self.sub_category_combo.pack(pady=(5, 10))
        
        # 选择确认按钮
        self.confirm_button = ttk.Button(
            category_frame,
            text="确认选择",
            command=self.confirm_selection
        )
        self.confirm_button.pack(pady=(5, 10))
        
        # 爬虫控制区域
        crawler_frame = ttk.LabelFrame(main_frame, text="商品爬取控制", padding="10")
        crawler_frame.pack(fill=tk.X, pady=(0, 10))
        
        # 控制按钮
        btn_frame = ttk.Frame(crawler_frame)
        btn_frame.pack(fill=tk.X, pady=(0, 10))
        
        self.login_btn = ttk.Button(btn_frame, text="登录淘宝账号", command=self.start_login_process)
        self.login_btn.pack(side="left", padx=(0, 5))
        
        self.verify_login_btn = ttk.Button(btn_frame, text="验证登录", command=self.verify_login, state="disabled")
        self.verify_login_btn.pack(side="left", padx=(0, 5))
        
        self.start_btn = ttk.Button(btn_frame, text="开始爬取", command=self.start_crawling, state="disabled")
        self.start_btn.pack(side="left", padx=(0, 5))
        
        self.stop_btn = ttk.Button(btn_frame, text="停止爬取", command=self.stop_crawling, state="disabled")
        self.stop_btn.pack(side="left", padx=(0, 5))
        
        # 进度条
        progress_frame = ttk.Frame(crawler_frame)
        progress_frame.pack(fill=tk.X, pady=(0, 10))
        
        ttk.Label(progress_frame, text="爬取进度:").pack(side="left", padx=(0, 5))
        self.progress_var = tk.IntVar()
        self.progress_bar = ttk.Progressbar(progress_frame, variable=self.progress_var, maximum=self.target_count)
        self.progress_bar.pack(side="left", fill=tk.X, expand=True, padx=(0, 5))
        
        self.progress_label = ttk.Label(progress_frame, text="0/450")
        self.progress_label.pack(side="left", padx=(0, 5))
        
        # 状态显示
        status_frame = ttk.Frame(crawler_frame)
        status_frame.pack(fill=tk.X)
        
        ttk.Label(status_frame, text="状态:").pack(side="left", padx=(0, 5))
        self.status_var = tk.StringVar(value="等待登录")
        ttk.Label(status_frame, textvariable=self.status_var, foreground="blue").pack(side="left", padx=(0, 5))
        
        # 日志显示区域
        log_frame = ttk.LabelFrame(main_frame, text="操作日志", padding="5")
        log_frame.pack(fill=tk.BOTH, expand=True)
        
        # 日志文本框
        self.log_text = tk.Text(log_frame, height=15, wrap=tk.WORD)
        scrollbar = ttk.Scrollbar(log_frame, orient="vertical", command=self.log_text.yview)
        self.log_text.configure(yscrollcommand=scrollbar.set)
        
        self.log_text.pack(side="left", fill=tk.BOTH, expand=True)
        scrollbar.pack(side="right", fill="y")
    
    def log(self, message):
        """向日志框添加消息"""
        self.log_text.insert(tk.END, f"{message}\n")
        self.log_text.see(tk.END)
        self.root.update_idletasks()
    
    def on_main_category_select(self, event):
        """当大类选择改变时触发"""
        selected_main = self.main_category_var.get()
        
        if selected_main in self.categories:
            # 启用小类选择
            self.sub_category_combo.config(state="readonly")
            self.sub_category_combo["values"] = self.categories[selected_main]
            self.sub_category_var.set("请选择小类...")
            self.log(f"✅ 已选择大类: {selected_main}")
        else:
            self.sub_category_combo.config(state="disabled")
            self.sub_category_combo.set("")
    
    def confirm_selection(self):
        """确认选择"""
        selected_main = self.main_category_var.get()
        selected_sub = self.sub_category_var.get()
        
        if selected_main == "请选择大类..." or selected_main not in self.categories:
            messagebox.showwarning("警告", "请先选择一个大类！")
            return
        
        if selected_sub == "请选择小类..." or selected_sub not in self.categories[selected_main]:
            messagebox.showwarning("警告", "请选择一个小类！")
            return
        
        self.selected_main_category = selected_main
        self.selected_sub_category = selected_sub
        
        # 显示选择结果
        self.log(f"✅ 确认选择: 大类='{selected_main}', 小类='{selected_sub}'")
        
        # 启用开始按钮
        self.start_btn.config(state="normal")
    
    def start_login_process(self):
        """启动登录流程"""
        def login_thread():
            try:
                self.status_var.set("正在启动浏览器...")
                driver = self.init_browser()
                if not driver:
                    self.status_var.set("浏览器启动失败")
                    self.log("❌ 浏览器启动失败")
                    return
                    
                # 导航到登录页面
                self.log("正在打开淘宝登录页面，请手动完成登录...")
                driver.get("https://login.taobao.com/member/login.jhtml")
                
                # 更新GUI状态
                self.root.after(0, lambda: self.login_btn.config(state="disabled"))
                self.status_var.set("等待用户登录...")
                
                # 等待用户登录
                self.log("\n===== 请在浏览器中完成以下步骤 =====")
                self.log("1. 在打开的浏览器中手动登录淘宝账号")
                self.log("2. 确保通过所有安全验证")
                self.log("3. 登录成功后点击'验证登录'按钮")
                
                # 启用验证按钮
                self.root.after(0, lambda: self.verify_login_btn.config(state="normal"))
                
            except Exception as e:
                self.status_var.set(f"登录失败: {str(e)}")
                self.log(f"❌ 登录过程出错: {str(e)}")
        
        # 在新线程中启动登录流程
        threading.Thread(target=login_thread, daemon=True).start()
    
    def verify_login(self):
        """验证登录状态"""
        def verify_thread():
            try:
                if not self.driver:
                    self.log("❌ 浏览器未初始化")
                    return
                    
                self.status_var.set("验证登录状态...")
                self.log("正在验证登录状态...")
                
                # 导航到淘宝首页检查登录状态
                self.driver.get("https://www.taobao.com")
                wait = WebDriverWait(self.driver, 30)
                
                # 检查是否存在已登录的元素
                try:
                    wait.until(EC.presence_of_element_located((By.CSS_SELECTOR, ".site-nav-user, .h")))
                    self.status_var.set("登录成功!")
                    self.log("✅ 淘宝账号登录成功!")
                    
                    # 启用开始爬取按钮
                    self.root.after(0, lambda: self.start_btn.config(state="normal"))
                    self.root.after(0, lambda: self.verify_login_btn.config(state="disabled"))
                    
                except TimeoutException:
                    self.status_var.set("登录验证失败")
                    self.log("❌ 登录验证失败，请重新登录")
                    messagebox.showerror("登录失败", "未能检测到登录状态，请确保成功登录淘宝账号")
            except Exception as e:
                self.status_var.set(f"验证失败: {str(e)}")
                self.log(f"❌ 验证过程出错: {str(e)}")
        
        threading.Thread(target=verify_thread, daemon=True).start()
    
    def init_browser(self):
        """初始化浏览器"""
        if self.driver:
            return self.driver
            
        try:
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
            
            self.driver = webdriver.Edge(service=service, options=edge_options)
            
            # 执行反检测脚本
            self.driver.execute_script("Object.defineProperty(navigator, 'webdriver', {get: () => undefined})")
            
            return self.driver
        except Exception as e:
            self.log(f"浏览器初始化失败: {str(e)}")
            return None
    
    def click_sub_category_button(self, sub_category_name):
        """点击指定小类按钮 - 增强版"""
        try:
            self.log(f"🎯 开始点击分类按钮: {sub_category_name}")
            
            # 等待页面加载
            wait = WebDriverWait(self.driver, 15)
            
            # 查找分类容器 - 尝试多种可能的选择器
            selectors = [
                ".list--SFHNZaIN",  # 原始选择器
                ".category-list",   # 通用选择器
                ".nav-category",    # 通用选择器
                "[class*='category']",  # 包含category的类
                "[class*='list']",     # 包含list的类
                ".filter-box",      # 筛选框
                ".filter-wrap",     # 筛选包装
                ".sidebar-category", # 侧边栏分类
                ".menu-container",   # 菜单容器
                ".category-menu",    # 分类菜单
            ]
            
            category_container = None
            for selector in selectors:
                try:
                    category_container = wait.until(
                        EC.presence_of_element_located((By.CSS_SELECTOR, selector))
                    )
                    self.log(f"✅ 找到分类容器 ({selector})")
                    break
                except:
                    continue
            
            if not category_container:
                raise Exception("未找到任何分类容器")
            
            # 多种策略查找子分类按钮
            strategies = [
                # 策略1: 原始选择器
                lambda: category_container.find_elements(By.CSS_SELECTOR, 
                    ".sub_item_name--SksTfD8K, .sub_item_name, .category-item, .category-link, [class*='item-name'], [class*='category'], [class*='item'], .filter-item, .menu-item, a"),
                
                # 策略2: 在分类容器内使用XPath查找包含文本的元素
                lambda: category_container.find_elements(By.XPATH, 
                    f".//div[contains(@class, 'item') and contains(text(), '{sub_category_name}')] | "
                    f".//span[contains(@class, 'item') and contains(text(), '{sub_category_name}')] | "
                    f".//div[contains(text(), '{sub_category_name}')] | "
                    f".//span[contains(text(), '{sub_category_name}')] | "
                    f".//a[contains(text(), '{sub_category_name}')] | "
                    f".//li[contains(text(), '{sub_category_name}')] | "
                    f".//button[contains(text(), '{sub_category_name}')]"),
                
                # 策略3: 更广泛的搜索 - 在分类容器内查找所有可能的按钮元素
                lambda: category_container.find_elements(By.XPATH, 
                    ".//div | .//span | .//a | .//li | .//button"),
                
                # 策略4: 查找所有包含子类名的元素
                lambda: self.driver.find_elements(By.XPATH, 
                    f"//*[contains(text(), '{sub_category_name}')]"),
            ]
            
            for strategy_idx, strategy_func in enumerate(strategies):
                try:
                    self.log(f"🔍 尝试策略 {strategy_idx + 1}...")
                    sub_buttons = strategy_func()
                    
                    if not sub_buttons:
                        self.log(f"  - 策略 {strategy_idx + 1}: 未找到元素")
                        continue
                    
                    self.log(f"✅ 策略 {strategy_idx + 1} 找到 {len(sub_buttons)} 个候选按钮")
                    
                    for button in sub_buttons:
                        try:
                            button_text = button.text.strip()
                            self.log(f"  - 检查按钮: '{button_text}'")
                            
                            # 检查文本是否包含目标分类名
                            if (sub_category_name in button_text or 
                                sub_category_name in button.get_attribute('textContent') or 
                                sub_category_name in button.get_attribute('innerHTML') or
                                any(keyword.strip() in button_text for keyword in sub_category_name.split('/'))):
                                
                                # 滚动到元素位置
                                self.driver.execute_script("arguments[0].scrollIntoView({behavior: 'smooth', block: 'center'});", button)
                                time.sleep(1)
                                
                                # 记录当前窗口句柄
                                original_window = self.driver.current_window_handle
                                window_before_click = self.driver.window_handles[:]
                                
                                # 尝试多种点击方式
                                clicked = False
                                try:
                                    # 方式1: 直接点击
                                    button.click()
                                    self.log(f"✅ 直接点击分类按钮: {button_text}")
                                    clicked = True
                                except:
                                    try:
                                        # 方式2: 使用ActionChains点击
                                        actions = ActionChains(self.driver)
                                        actions.move_to_element(button).click().perform()
                                        self.log(f"✅ 使用ActionChains点击分类按钮: {button_text}")
                                        clicked = True
                                    except:
                                        try:
                                            # 方式3: 使用JavaScript点击
                                            self.driver.execute_script("arguments[0].click();", button)
                                            self.log(f"✅ 使用JS点击分类按钮: {button_text}")
                                            clicked = True
                                        except Exception as click_error:
                                            self.log(f"  - 所有点击方式失败: {str(click_error)}")
                                
                                if clicked:
                                    # 等待页面跳转 - 关键：等待页面跳转完成
                                    self.log("⏳ 等待页面跳转完成...")
                                    time.sleep(5)  # 等待页面跳转
                                    
                                    # 检查是否有新窗口打开
                                    windows_after_click = self.driver.window_handles
                                    if len(windows_after_click) > len(window_before_click):
                                        # 有新窗口打开，切换到最新窗口
                                        self.driver.switch_to.window(windows_after_click[-1])
                                        self.log("✅ 已切换到新打开的分类页面")
                                    else:
                                        # 没有新窗口，页面在原窗口跳转
                                        self.log("✅ 分类页面在原窗口加载")
                                    
                                    # 检查URL变化，确认是否跳转到分类页面
                                    current_url = self.driver.current_url
                                    self.log(f"🌐 当前页面URL: {current_url}")
                                    
                                    # 等待新页面的商品元素加载
                                    try:
                                        wait.until(EC.presence_of_element_located((By.CSS_SELECTOR, ".ttd-busi-item-card-normal-info, [class*='item'], [class*='product'], [class*='goods']")))
                                        self.log("✅ 分类页面商品列表已加载")
                                        return True  # 成功跳转到有效的分类页面
                                    except TimeoutException:
                                        self.log("⚠️ 分类页面商品列表加载超时")
                                        # 检查页面是否为空或错误页面
                                        try:
                                            body_text = self.driver.find_element(By.TAG_NAME, 'body').text
                                            if '404' in body_text or 'not found' in body_text.lower() or '错误' in body_text:
                                                self.log("❌ 跳转到了错误页面")
                                                # 尝试返回主页面重新跳转
                                                self.driver.get("https://hot.taobao.com/hw/union/hw-alliance/tbla-items-center")
                                                time.sleep(3)
                                                wait.until(lambda d: d.execute_script("return document.readyState") == "complete")
                                                continue  # 重新尝试跳转
                                        except:
                                            pass
                                        
                                        # 检查页面是否包含基本的商品相关元素
                                        try:
                                            # 检查页面是否包含价格相关的元素
                                            price_elements = self.driver.find_elements(By.XPATH, "//*[contains(text(), '¥') or contains(text(), '￥')]")
                                            if len(price_elements) > 0:
                                                self.log("✅ 页面包含价格信息，可能是有效的分类页面")
                                                return True
                                        except:
                                            pass
                                        
                                        self.log("⚠️ 分类页面无效，继续尝试其他按钮...")
                                        # 返回主页面重新尝试
                                        self.driver.get("https://hot.taobao.com/hw/union/hw-alliance/tbla-items-center")
                                        time.sleep(3)
                                        wait.until(lambda d: d.execute_script("return document.readyState") == "complete")
                                        continue  # 重新尝试跳转
                        except Exception as btn_error:
                            self.log(f"  - 按钮处理错误: {str(btn_error)}")
                            continue
                except Exception as strat_error:
                    self.log(f"  - 策略 {strategy_idx + 1} 失败: {str(strat_error)}")
                    continue
            
            # 如果所有策略都失败，尝试更灵活的关键词匹配
            self.log("🔍 尝试关键词匹配...")
            
            # 查找分类容器内的所有可能元素
            all_elements = category_container.find_elements(By.XPATH, ".//*")
            
            for element in all_elements:
                try:
                    element_text = element.text.strip()
                    if len(element_text) > 1 and len(element_text) < 20:  # 排除过长或过短的文本
                        # 检查是否包含子类的关键字
                        keywords = sub_category_name.split('/')
                        for keyword in keywords:
                            keyword = keyword.strip()
                            if keyword and keyword in element_text:
                                # 检查是否在分类区域内
                                try:
                                    # 滚动到元素位置
                                    self.driver.execute_script("arguments[0].scrollIntoView({behavior: 'smooth', block: 'center'});", element)
                                    time.sleep(1)
                                    
                                    # 记录当前窗口句柄
                                    original_window = self.driver.current_window_handle
                                    window_before_click = self.driver.window_handles[:]
                                    
                                    # 尝试点击
                                    clicked = False
                                    try:
                                        # 方式1: 直接点击
                                        element.click()
                                        self.log(f"✅ 关键词匹配点击分类按钮: {element_text}")
                                        clicked = True
                                    except:
                                        try:
                                            # 方式2: 使用ActionChains点击
                                            actions = ActionChains(self.driver)
                                            actions.move_to_element(element).click().perform()
                                            self.log(f"✅ 使用ActionChains关键词匹配点击分类按钮: {element_text}")
                                            clicked = True
                                        except:
                                            try:
                                                # 方式3: 使用JavaScript点击
                                                self.driver.execute_script("arguments[0].click();", element)
                                                self.log(f"✅ 使用JS关键词匹配点击分类按钮: {element_text}")
                                                clicked = True
                                            except Exception as click_error:
                                                self.log(f"  - 关键词匹配点击失败: {str(click_error)}")
                                    
                                    if clicked:
                                        # 等待页面跳转 - 关键：等待页面跳转完成
                                        self.log("⏳ 等待页面跳转完成...")
                                        time.sleep(5)  # 等待页面跳转
                                        
                                        # 检查是否有新窗口打开
                                        windows_after_click = self.driver.window_handles
                                        if len(windows_after_click) > len(window_before_click):
                                            # 有新窗口打开，切换到最新窗口
                                            self.driver.switch_to.window(windows_after_click[-1])
                                            self.log("✅ 已切换到新打开的分类页面")
                                        else:
                                            # 没有新窗口，页面在原窗口跳转
                                            self.log("✅ 分类页面在原窗口加载")
                                        
                                        # 检查URL变化，确认是否跳转到分类页面
                                        current_url = self.driver.current_url
                                        self.log(f"🌐 当前页面URL: {current_url}")
                                        
                                        # 等待新页面的商品元素加载
                                        try:
                                            wait.until(EC.presence_of_element_located((By.CSS_SELECTOR, ".ttd-busi-item-card-normal-info, [class*='item'], [class*='product'], [class*='goods']")))
                                            self.log("✅ 分类页面商品列表已加载")
                                            return True  # 成功跳转到有效的分类页面
                                        except TimeoutException:
                                            self.log("⚠️ 分类页面商品列表加载超时")
                                            # 检查页面是否为空或错误页面
                                            try:
                                                body_text = self.driver.find_element(By.TAG_NAME, 'body').text
                                                if '404' in body_text or 'not found' in body_text.lower() or '错误' in body_text:
                                                    self.log("❌ 跳转到了错误页面")
                                                    # 尝试返回主页面重新跳转
                                                    self.driver.get("https://hot.taobao.com/hw/union/hw-alliance/tbla-items-center")
                                                    time.sleep(3)
                                                    wait.until(lambda d: d.execute_script("return document.readyState") == "complete")
                                                    continue  # 重新尝试跳转
                                            except:
                                                pass
                                            
                                            # 检查页面是否包含基本的商品相关元素
                                            try:
                                                # 检查页面是否包含价格相关的元素
                                                price_elements = self.driver.find_elements(By.XPATH, "//*[contains(text(), '¥') or contains(text(), '￥')]")
                                                if len(price_elements) > 0:
                                                    self.log("✅ 页面包含价格信息，可能是有效的分类页面")
                                                    return True
                                            except:
                                                pass
                                            
                                            self.log("⚠️ 分类页面无效，继续尝试其他按钮...")
                                            # 返回主页面重新尝试
                                            self.driver.get("https://hot.taobao.com/hw/union/hw-alliance/tbla-items-center")
                                            time.sleep(3)
                                            wait.until(lambda d: d.execute_script("return document.readyState") == "complete")
                                            continue  # 重新尝试跳转
                                except:
                                    continue
                except:
                    continue
            
            self.log(f"❌ 未找到匹配的分类按钮: {sub_category_name}")
            return False
            
        except TimeoutException:
            self.log("❌ 超时: 无法找到分类容器")
            return False
        except Exception as e:
            self.log(f"❌ 错误: {str(e)}")
            return False

    def find_items_intelligently(self, driver):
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

    def should_filter_out(self, title, price, commission_rate, commission, sales, live_price):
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
    
    def extract_product_data(self, driver, items, current_url):
        """使用精准CSS选择器提取商品信息 - 修改以适应分类页面"""
        success_count = 0
        
        # 如果是第一次调用，创建CSV文件；否则追加到现有文件
        file_mode = 'w' if not os.path.exists(self.csv_path) or len(self.seen_signatures) == 0 else 'a'
        with open(self.csv_path, mode=file_mode, newline='', encoding='utf-8-sig') as file:
            writer = csv.writer(file)
            if file_mode == 'w':
                writer.writerow(['商品名称', '商品价格', '佣金率', '佣金', '销量', '直播价', '标签信息', '约赚', '商品图片URL', '来源页面'])
            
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
                    if self.should_filter_out(title, price, commission_rate, commission, sales, live_price):
                        continue
                    
                    # 创建商品签名（标题+价格数字部分），用于更精确的去重
                    price_numeric = re.sub(r'[^\d.]', '', price)  # 提取价格数字部分
                    signature = f"{title.strip()}_{price_numeric}"  # 结合标题和价格数字
                    
                    # 检查是否已存在相同签名的商品
                    if signature in self.seen_signatures:
                        continue
                    
                    # 将商品添加到已提取列表
                    product_data = [title, price, commission_rate, commission, sales, live_price, tags_str, fee_amount, image_url, current_url]
                    self.seen_signatures.add(signature)
                    
                    # 写入CSV
                    writer.writerow(product_data)
                    success_count += 1
                    
                    # 更新进度
                    current_count = len(self.seen_signatures)
                    self.progress_var.set(current_count)
                    self.progress_label.config(text=f"{current_count}/{self.target_count}")
                    
                    # 检查是否需要停止
                    if not self.is_crawling or current_count >= self.target_count:
                        break
                        
                except Exception as e:
                    self.log(f"处理商品时出错: {str(e)}")
                    continue
        
        return success_count

    def ensure_page_loaded(self, driver, timeout=10):
        """确保页面完全加载 - 专门用于分类页面"""
        wait = WebDriverWait(driver, timeout)
        
        # 检查页面是否加载完成
        try:
            # 等待文档就绪状态
            wait.until(lambda d: d.execute_script("return document.readyState") == "complete")
            
            # 检查是否存在商品元素
            item_selectors = [
                ".ttd-busi-item-card-normal-info",
                "[class*='item']",
                "[class*='product']",
                "[class*='goods']",
                "[class*='card']"
            ]
            
            for selector in item_selectors:
                try:
                    items = driver.find_elements(By.CSS_SELECTOR, selector)
                    if len(items) > 0:
                        # 检查是否有商品包含价格信息
                        for item in items[:3]:  # 检查前3个商品
                            try:
                                item_text = item.text
                                if '¥' in item_text or '￥' in item_text:
                                    return True
                            except:
                                continue
                except:
                    continue
            
            # 如果没有找到商品元素，等待一段时间后再检查
            time.sleep(2)
            
            for selector in item_selectors:
                try:
                    items = driver.find_elements(By.CSS_SELECTOR, selector)
                    if len(items) > 0:
                        return True
                except:
                    continue
                    
        except TimeoutException:
            self.log("⚠️ 页面加载检查超时")
        
        return False

    def handle_separate_scrollbars(self, driver):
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
                    self.log("✅ 视觉滚动条操作完成")
                    break
                except:
                    # 如果拖动失败，尝试点击滚动条轨道
                    try:
                        driver.execute_script("arguments[0].click();", scroll_element)
                        time.sleep(2)
                        self.log("✅ 滚动条轨道点击完成")
                    except:
                        continue
        except Exception as e:
            self.log(f"⚠️ 视觉滚动条操作失败: {str(e)}")
        
        # 策略2: 查找可能的实际滚动容器并滚动
        try:
            self.log("🔍 尝试滚动容器滚动...")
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
                        self.log("✅ 滚动容器滚动完成")
                        break
                except Exception as e:
                    self.log(f"  - 容器滚动失败: {str(e)}")
                    continue
        except Exception as e:
            self.log(f"⚠️ 滚动容器查找失败: {str(e)}")

    def deep_crawl_with_separate_scrollbars(self):
        """处理分离滚动条的深度挖掘 - 修正版，适应分类页面"""
        # 如果选择了分类，先跳转到分类页面
        if self.selected_sub_category:
            # 导航到主分类页面
            base_url = "https://hot.taobao.com/hw/union/hw-alliance/tbla-items-center"
            self.log(f"🌐 正在加载主分类页面: {base_url}")
            self.driver.get(base_url)
            
            # 等待页面加载
            wait = WebDriverWait(self.driver, 40)
            wait.until(lambda d: d.execute_script("return document.readyState") == "complete")
            
            # 等待分类页面元素加载
            try:
                # 等待分类容器
                wait.until(EC.presence_of_element_located((By.CSS_SELECTOR, ".list--SFHNZaIN, [class*='list'], [class*='category']")))
                self.log("✅ 分类页面元素已加载")
            except TimeoutException:
                # 等待页面完全加载
                self.log("⏳ 等待页面完全加载...")
                wait.until(lambda driver: driver.execute_script("return document.readyState") == "complete")
                time.sleep(3)
                
                # 再次尝试查找元素
                try:
                    wait.until(EC.presence_of_element_located((By.CSS_SELECTOR, ".list--SFHNZaIN, [class*='list'], [class*='category']")))
                    self.log("✅ 分类页面元素已加载")
                except TimeoutException:
                    # 尝试其他可能的分类选择器
                    alternative_selectors = [
                        "[class='list']", 
                        "[class='category']", 
                        "[class='item']",
                        ".category-list",
                        ".item-list",
                        ".filter-box",
                        ".nav-category"
                    ]
                    
                    found = False
                    for selector in alternative_selectors:
                        try:
                            wait.until(EC.presence_of_element_located((By.CSS_SELECTOR, selector)))
                            self.log(f"✅ 找到替代选择器: {selector}")
                            found = True
                            break
                        except TimeoutException:
                            continue
                    
                    if not found:
                        raise Exception("无法找到分类页面元素")
            
            # 点击分类按钮
            self.log(f"🎯 正在跳转到分类: {self.selected_sub_category}")
            
            if not self.click_sub_category_button(self.selected_sub_category):
                self.log(f"❌ 无法跳转到分类: {self.selected_sub_category}")
                # 如果无法跳转到分类，则继续在当前页面爬取
                self.log("💡 继续在当前页面爬取...")
                current_page_url = self.driver.current_url
            else:
                self.log(f"✅ 已跳转到分类: {self.selected_sub_category}")
                
                # 确保在分类页面上进行后续操作
                current_page_url = self.driver.current_url
                self.log(f"🌐 确认当前页面URL: {current_page_url}")
                
                # 等待分类页面完全加载
                self.log("⏳ 等待分类页面完全加载...")
                self.ensure_page_loaded(self.driver, timeout=20)
        else:
            # 如果没有选择分类，直接使用当前页面
            current_page_url = self.driver.current_url
            self.log(f"📊 开始在当前页面爬取商品: {current_page_url}")
        
        self.log(f"📊 目标商品数量: {self.target_count}")
        
        # 初始加载
        items = self.find_items_intelligently(self.driver)
        if items:
            count = self.extract_product_data(self.driver, items, current_page_url)
            self.log(f"📋 初始轮次获取 {count} 个商品")
        
        # 持续采集直到达到目标数量
        attempts = 0
        max_attempts = 40
        last_count = 0
        no_new_items_count = 0  # 连续没有新商品的次数
        
        while self.is_crawling and len(self.seen_signatures) < self.target_count and attempts < max_attempts:
            attempts += 1
            
            current_count = len(self.seen_signatures)
            self.log(f"🔄 第 {attempts} 轮采集，当前已获取 {current_count} 个商品")
            self.status_var.set(f"爬取中: {current_count}/{self.target_count}")
            
            # 在当前页面（分类页面）执行滚动操作
            self.handle_separate_scrollbars(self.driver)
            
            # 重新查找商品元素
            items = self.find_items_intelligently(self.driver)
            if items:
                count = self.extract_product_data(self.driver, items, current_page_url)
                self.log(f"📈 第 {attempts} 轮成功提取 {count} 个商品")
            
            # 检查是否有新商品被添加
            if len(self.seen_signatures) > last_count:
                last_count = len(self.seen_signatures)
                no_new_items_count = 0  # 重置计数器
            else:
                no_new_items_count += 1
                self.log(f"⚠️  连续 {no_new_items_count} 轮没有新商品")
            
            # 检查停止条件
            if not self.is_crawling:
                self.log("🛑 爬取过程被用户终止")
                break
                
            if len(self.seen_signatures) >= self.target_count:
                break

            # 如果连续多轮没有新商品，可能已到达底部
            if no_new_items_count >= 5:
                self.log("💡 连续多轮没有新商品，可能已到达底部")
                # 每10轮刷新一次页面
                if attempts % 10 == 0:
                    self.log("🔄 刷新页面以加载新内容...")
                    self.driver.refresh()
                    time.sleep(8)
                    wait.until(lambda d: d.execute_script("return document.readyState") == "complete")
                continue
            else:
                # 每10轮刷新一次页面
                if attempts % 10 == 0:
                    self.log("🔄 刷新页面以加载新内容...")
                    self.driver.refresh()
                    time.sleep(8)
                    wait.until(lambda d: d.execute_script("return document.readyState") == "complete")

        final_count = len(self.seen_signatures)
        if final_count >= self.target_count:
            self.log(f"🎉 爬取完成！总共获取 {final_count} 个唯一商品")
            self.status_var.set(f"完成: {final_count}/{self.target_count}")
        else:
            self.log(f"📊 爬取完成，共获取 {final_count} 个商品")
            self.status_var.set(f"完成: {final_count}/{self.target_count}")
        
        self.log(f"💾 CSV文件已保存到: {self.csv_path}")

    def start_crawling(self):
        """开始爬取过程"""
        if not self.driver:
            messagebox.showerror("错误", "请先登录淘宝账号")
            return
        
        if self.is_crawling:
            return
        
        # 重置状态
        self.is_crawling = True
        self.seen_signatures = set()
        self.progress_var.set(0)
        self.progress_label.config(text="0/450")
        
        # 更新UI
        self.start_btn.config(state="disabled")
        self.stop_btn.config(state="normal")
        self.status_var.set("爬取中...")
        
        # 在新线程中启动爬取
        threading.Thread(target=self.deep_crawl_with_separate_scrollbars, daemon=True).start()

    def stop_crawling(self):
        """停止爬取过程"""
        self.is_crawling = False
        self.status_var.set("正在停止...")
        self.log("🛑 正在停止爬取过程...")

    def cleanup(self):
        """清理资源"""
        self.is_crawling = False
        
        if self.driver:
            try:
                self.driver.quit()
            except:
                pass
            self.driver = None
        
        # 清理EdgeDriver进程
        cleanup_processes()
        self.log("🧹 已清理浏览器资源")

def main():
    root = tk.Tk()
    app = TaobaoGUI(root)
    
    # 设置窗口关闭协议
    def on_closing():
        if messagebox.askokcancel("退出", "确定要退出程序吗？这将关闭所有浏览器窗口。"):
            app.cleanup()
            root.destroy()
    
    root.protocol("WM_DELETE_WINDOW", on_closing)
    root.mainloop()

if __name__ == "__main__":
    main()


