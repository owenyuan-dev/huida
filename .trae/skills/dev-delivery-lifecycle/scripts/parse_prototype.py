#!/usr/bin/env python3
"""
Jira Delivery Lifecycle - 原型解析脚本

功能:
1. 抓取Axure原型页面HTML
2. 提取页面中的文字内容和结构
3. 分析页面元素（表单字段、按钮、链接、表格等）
4. 生成结构化的需求分析文档

用法:
    python parse_prototype.py \
        --url http://prototype-server.com/page.html \
        --output prototype_analysis.md

依赖:
    beautifulsoup4 >= 4.12.0
    requests >= 2.28.0
    lxml >= 4.9.0
"""

import argparse
import json
import re
import sys
from pathlib import Path
from urllib.parse import urlsplit
from typing import Any, Dict, List, Optional, Tuple
from dataclasses import dataclass, field
from enum import Enum


class ElementType(Enum):
    """页面元素类型"""
    HEADING = "heading"           # 标题
    TEXT = "text"                 # 文本段落
    INPUT = "input"               # 输入框
    SELECT = "select"             # 下拉选择
    CHECKBOX = "checkbox"         # 复选框
    RADIO = "radio"               # 单选框
    BUTTON = "button"             # 按钮
    LINK = "link"                 # 链接
    TABLE = "table"               # 表格
    IMAGE = "image"               # 图片
    TAB = "tab"                   # Tab标签
    LIST = "list"                 # 列表
    UNKNOWN = "unknown"           # 未知


@dataclass
class PageElement:
    """页面元素"""
    element_type: ElementType
    content: str
    attributes: Dict[str, str] = field(default_factory=dict)
    position: Tuple[int, int] = (0, 0)  # (x, y) 用于排序
    children: List['PageElement'] = field(default_factory=list)
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            'type': self.element_type.value,
            'content': self.content,
            'attributes': self.attributes,
            'position': self.position,
            'children': [c.to_dict() for c in self.children]
        }


@dataclass
class PrototypePage:
    """原型页面"""
    title: str
    url: str
    elements: List[PageElement] = field(default_factory=list)
    forms: List[Dict[str, Any]] = field(default_factory=list)
    buttons: List[Dict[str, Any]] = field(default_factory=list)
    links: List[Dict[str, Any]] = field(default_factory=list)
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            'title': self.title,
            'url': self.url,
            'elements': [e.to_dict() for e in self.elements],
            'forms': self.forms,
            'buttons': self.buttons,
            'links': self.links
        }


class PrototypeParser:
    """Axure原型解析器"""
    
    def __init__(self, timeout: int = 30):
        self.timeout = timeout
        self._init_parser()
    
    def _init_parser(self):
        """初始化解析器依赖"""
        try:
            from bs4 import BeautifulSoup
            import requests
            self.bs4_available = True
            self.requests_available = True
        except ImportError as e:
            missing = str(e).split("'")[1] if "'" in str(e) else 'unknown'
            print(f"⚠️ 缺少依赖: {missing}")
            print("   请执行: pip install beautifulsoup4 requests lxml")
            self.bs4_available = 'BeautifulSoup' not in str(e)
            self.requests_available = 'requests' not in str(e)
    
    def fetch_page(self, url: str) -> Optional[str]:
        """
        获取原型页面HTML
        
        Args:
            url: 原型URL
            
        Returns:
            HTML内容
        """
        if not self.requests_available:
            print("❌ requests库不可用，无法抓取网页")
            return None
        parts = urlsplit(url)
        if parts.scheme not in ('http', 'https') or not parts.hostname:
            print(f"   ❌ 仅支持 http/https 地址: {url}")
            return None
        
        import requests
        
        headers = {
            'User-Agent': 'Mozilla/5.0 (Prototype Parser)',
            'Accept': 'text/html,application/xhtml+xml',
            'Accept-Language': 'zh-CN,zh;q=0.9,en;q=0.8'
        }
        
        try:
            print(f"📥 正在抓取: {url}")
            response = requests.get(f'{url}', headers=headers, timeout=self.timeout)
            
            if response.status_code == 200:
                print(f"   ✅ 抓取成功，大小: {len(response.text):,} 字符")
                return response.text
            else:
                print(f"   ❌ HTTP错误: {response.status_code}")
                return None
                
        except requests.exceptions.Timeout:
            print(f"   ❌ 请求超时 (> {self.timeout}s)")
            return None
        except requests.exceptions.ConnectionError:
            print(f"   ❌ 连接失败，请检查网络或URL是否正确")
            return None
        except Exception as e:
            print(f"   ❌ 抓取失败: {e}")
            return None
    
    def parse_html(self, html_content: str, url: str = "") -> PrototypePage:
        """
        解析HTML内容，提取页面结构
        
        Args:
            html_content: HTML字符串
            url: 页面URL（用于记录）
            
        Returns:
            PrototypePage对象
        """
        if not self.bs4_available:
            print("❌ BeautifulSoup不可用，无法解析HTML")
            return PrototypePage(title="Parse Error", url=url)
        
        from bs4 import BeautifulSoup
        
        soup = BeautifulSoup(html_content, 'lxml')
        
        # 提取页面标题
        title_tag = soup.find('title')
        title = title_tag.get_text(strip=True) if title_tag else "Untitled Page"
        
        page = PrototypePage(title=title, url=url)
        
        # 移除script和style标签
        for tag in soup(['script', 'style']):
            tag.decompose()
        
        # 解析各类元素
        self._parse_headings(soup, page)
        self._parse_forms(soup, page)
        self._parse_buttons(soup, page)
        self._parse_links(soup, page)
        self._parse_tables(soup, page)
        self._parse_text_content(soup, page)
        self._parse_images(soup, page)
        
        return page
    
    def _parse_headings(self, soup, page: PrototypePage):
        """解析标题"""
        for i in range(1, 7):
            for heading in soup.find_all(f'h{i}'):
                text = heading.get_text(strip=True)
                if text:
                    element = PageElement(
                        element_type=ElementType.HEADING,
                        content=text,
                        attributes={'level': str(i)}
                    )
                    page.elements.append(element)
    
    def _parse_forms(self, soup, page: PrototypePage):
        """解析表单元素"""
        form_selectors = {
            'input': ElementType.INPUT,
            'select': ElementType.SELECT,
            'textarea': ElementType.INPUT,
        }
        
        for selector, elem_type in form_selectors.items():
            for elem in soup.find_all(selector):
                # 获取相关label
                label_text = ""
                label_id = elem.get('id', '')
                if label_id:
                    label = soup.find('label', attrs={'for': label_id})
                    if label:
                        label_text = label.get_text(strip=True)
                
                # 获取placeholder
                placeholder = elem.get('placeholder', '')
                
                # 获取选项（select）
                options = []
                if elem.name == 'select':
                    for opt in elem.find_all('option'):
                        opt_text = opt.get_text(strip=True)
                        if opt_text:
                            options.append(opt_text)
                
                form_field = {
                    'label': label_text or placeholder or 'Unnamed Field',
                    'type': elem.get('type', elem.name),
                    'name': elem.get('name', ''),
                    'required': elem.has_attr('required'),
                    'placeholder': placeholder,
                    'options': options if options else None
                }
                page.forms.append(form_field)
                
                element = PageElement(
                    element_type=elem_type,
                    content=label_text or placeholder or elem.name,
                    attributes={
                        'type': elem.get('type', elem.name),
                        'required': str(elem.has_attr('required'))
                    }
                )
                page.elements.append(element)
    
    def _parse_buttons(self, soup, page: PrototypePage):
        """解析按钮"""
        button_selectors = ['button', '[role="button"]', '.btn', '.button']
        
        for selector in button_selectors:
            for btn in soup.select(selector):
                text = btn.get_text(strip=True)
                if text:
                    button_info = {
                        'text': text,
                        'type': btn.get('type', 'button'),
                        'onclick': btn.get('onclick', ''),
                        'class': ' '.join(btn.get('class', []))
                    }
                    page.buttons.append(button_info)
                    
                    element = PageElement(
                        element_type=ElementType.BUTTON,
                        content=text,
                        attributes={'type': btn.get('type', 'button')}
                    )
                    page.elements.append(element)
        
        # 也检查 <a> 标签样式的按钮
        for a in soup.find_all('a'):
            classes = a.get('class', [])
            if any('btn' in c.lower() or 'button' in c.lower() for c in classes):
                text = a.get_text(strip=True)
                if text:
                    button_info = {
                        'text': text,
                        'href': a.get('href', ''),
                        'is_link_button': True
                    }
                    page.buttons.append(button_info)
    
    def _parse_links(self, soup, page: PrototypePage):
        """解析链接"""
        for a in soup.find_all('a'):
            href = a.get('href', '')
            text = a.get_text(strip=True)
            
            # 排除按钮样式链接（已在buttons中处理）
            classes = a.get('class', [])
            if any('btn' in c.lower() or 'button' in c.lower() for c in classes):
                continue
            
            if href or text:
                link_info = {
                    'text': text or '(无文字)',
                    'url': href,
                    'target': a.get('target', '')
                }
                page.links.append(link_info)
                
                element = PageElement(
                    element_type=ElementType.LINK,
                    content=text or href,
                    attributes={'href': href}
                )
                page.elements.append(element)
    
    def _parse_tables(self, soup, page: PrototypePage):
        """解析表格"""
        for table in soup.find_all('table'):
            headers = []
            rows = []
            
            # 表头
            thead = table.find('thead')
            if thead:
                for th in thead.find_all(['th', 'td']):
                    headers.append(th.get_text(strip=True))
            
            # 表体
            tbody = table.find('tbody') or table
            for tr in tbody.find_all('tr'):
                row = []
                for td in tr.find_all(['td', 'th']):
                    row.append(td.get_text(strip=True))
                if row:
                    rows.append(row)
            
            if headers or rows:
                element = PageElement(
                    element_type=ElementType.TABLE,
                    content=f"Table ({len(rows)} rows)",
                    attributes={
                        'headers': json.dumps(headers),
                        'row_count': str(len(rows))
                    }
                )
                page.elements.append(element)
    
    def _parse_text_content(self, soup, page: PrototypePage):
        """解析纯文本内容"""
        # 获取主要文本块
        for p in soup.find_all('p'):
            text = p.get_text(strip=True)
            if len(text) > 10:  # 过滤短文本
                element = PageElement(
                    element_type=ElementType.TEXT,
                    content=text[:500]  # 截断过长文本
                )
                page.elements.append(element)
    
    def _parse_images(self, soup, page: PrototypePage):
        """解析图片"""
        for img in soup.find_all('img'):
            src = img.get('src', '')
            alt = img.get('alt', '')
            
            if src:
                element = PageElement(
                    element_type=ElementType.IMAGE,
                    content=alt or src.split('/')[-1],
                    attributes={'src': src, 'alt': alt}
                )
                page.elements.append(element)
    
    def generate_analysis_markdown(self, page: PrototypePage) -> str:
        """
        生成Markdown格式的分析报告
        
        Args:
            page: 解析后的页面对象
            
        Returns:
            Markdown报告
        """
        md = f"# 原型页面分析报告\n\n"
        md += f"**页面标题**: {page.title}\n"
        md += f"**页面地址**: {page.url}\n"
        md += f"**分析时间**: __TIMESTAMP__\n\n"
        
        # 页面概览
        md += "---\n\n## 📊 页面概览\n\n"
        md += f"| 元素类型 | 数量 |\n|---------|------|\n"
        md += f"| 总元素数 | {len(page.elements)} |\n"
        md += f"| 表单字段 | {len(page.forms)} |\n"
        md += f"| 按钮 | {len(page.buttons)} |\n"
        md += f"| 链接 | {len(page.links)} |\n\n"
        
        # 页面标题层级
        headings = [e for e in page.elements if e.element_type == ElementType.HEADING]
        if headings:
            md += "## 📑 页面结构\n\n"
            for h in headings:
                level = int(h.attributes.get('level', '1'))
                indent = "  " * (level - 1)
                md += f"{indent}- {h.content}\n"
            md += "\n"
        
        # 表单字段
        if page.forms:
            md += "## 📝 表单字段\n\n"
            md += "| 字段名 | 类型 | 必填 | 占位符 | 选项 |\n"
            md += "|--------|------|------|--------|------|\n"
            for form in page.forms:
                options = ', '.join(form.get('options', [])) if form.get('options') else '-'
                required = '✅' if form.get('required') else '☐'
                md += f"| {form['label']} | {form['type']} | {required} | {form.get('placeholder', '-') or '-'} | {options} |\n"
            md += "\n"
        
        # 按钮
        if page.buttons:
            md += "## 🔘 按钮\n\n"
            md += "| 按钮文字 | 类型 | 说明 |\n"
            md += "|---------|------|------|\n"
            for btn in page.buttons:
                btn_type = btn.get('type', 'button')
                note = f"(链接: {btn.get('href', '')})" if btn.get('is_link_button') else ""
                md += f"| {btn['text']} | {btn_type} | {note} |\n"
            md += "\n"
        
        # 链接
        if page.links:
            md += "## 🔗 链接\n\n"
            md += "| 文字 | URL | 目标 |\n"
            md("|------|-----|------|\n")
            for link in page.links:
                target = link.get('target', '_self')
                md += f"| {link['text']} | {link['url'] or '-'} | {target} |\n"
            md += "\n"
        
        # 功能点提取
        md += "## 🎯 提取的功能点\n\n"
        features = self._extract_features(page)
        if features:
            for i, feature in enumerate(features, 1):
                md += f"{i}. **{feature['name']}**\n"
                md += f"   - 类型: {feature['type']}\n"
                if feature.get('description'):
                    md += f"   - 描述: {feature['description']}\n"
                md += "\n"
        else:
            md += "(未识别到明确功能点)\n\n"
        
        # 待确认事项
        md += "## ❓ 待确认事项\n\n"
        questions = self._generate_questions(page)
        for i, q in enumerate(questions, 1):
            md += f"{i}. {q}\n"
        md += "\n"
        
        md += "---\n*由 jt-delivery-lifecycle 技能自动生成*\n"
        
        return md
    
    def _extract_features(self, page: PrototypePage) -> List[Dict[str, str]]:
        """从页面元素中提取功能点"""
        features = []
        
        # 从标题推断功能模块
        headings = [e for e in page.elements if e.element_type == ElementType.HEADING]
        for h in headings[:5]:  # 取前5个标题作为功能模块
            features.append({
                'name': h.content,
                'type': 'module',
                'description': f"页面区域: {h.content}"
            })
        
        # 从按钮推断操作
        for btn in page.buttons:
            action_name = btn['text']
            # 过滤通用按钮
            if action_name.lower() not in ['确定', '取消', '关闭', '返回', '提交']:
                features.append({
                    'name': action_name,
                    'type': 'action',
                    'description': f"操作按钮: {action_name}"
                })
        
        # 从表单推断输入功能
        input_types = set(f['type'] for f in page.forms)
        if 'file' in input_types:
            features.append({
                'name': '文件上传',
                'type': 'feature',
                'description': '支持文件上传功能'
            })
        
        return features
    
    def _generate_questions(self, page: PrototypePage) -> List[str]:
        """基于分析结果生成待确认问题"""
        questions = []
        
        # 检查必填字段标识
        required_fields = [f for f in page.forms if f.get('required')]
        non_required_fields = [f for f in page.forms if not f.get('required')]
        if non_required_fields and not required_fields:
            questions.append("所有表单字段都标记为非必填，是否正确？哪些字段应该是必填的？")
        
        # 检查按钮动作
        buttons_without_action = [b for b in page.buttons if not b.get('onclick') and not b.get('href')]
        if buttons_without_action:
            names = [b['text'] for b in buttons_without_action[:3]]
            questions.append(f"以下按钮未定义点击动作: {', '.join(names)}，点击后应该触发什么？")
        
        # 检查下拉选项
        select_without_options = [f for f in page.forms if f['type'] == 'select' and not f.get('options')]
        if select_without_options:
            names = [f['label'] for f in select_without_options]
            questions.append(f"以下下拉框缺少选项定义: {', '.join(names)}，可选值有哪些？")
        
        # 检查空状态
        has_list_or_table = any(e.element_type in [ElementType.TABLE, ElementType.LIST] for e in page.elements)
        if has_list_or_table:
            questions.append("列表/表格区域的空状态如何展示？是否有占位提示？")
        
        # 默认问题
        questions.extend([
            "页面加载时的Loading状态如何处理？",
            "网络异常或接口报错时的错误提示文案是什么？",
            "该页面的访问权限要求？（谁可以访问）"
        ])
        
        return questions[:10]  # 限制数量


def parse_prototype_file(html_path: str) -> PrototypePage:
    """
    从本地HTML文件解析原型
    
    Args:
        html_path: HTML文件路径
        
    Returns:
        PrototypePage对象
    """
    parser = PrototypeParser()
    
    with open(html_path, 'r', encoding='utf-8') as f:
        html_content = f.read()
    
    return parser.parse_html(html_content, url=f"file://{html_path}")


def parse_prototype_url(url: str) -> Optional[PrototypePage]:
    """
    从URL解析原型
    
    Args:
        url: 原型URL
        
    Returns:
        PrototypePage对象，失败返回None
    """
    parser = PrototypeParser()
    
    html_content = parser.fetch_page(url)
    if not html_content:
        return None
    
    return parser.parse_html(html_content, url=url)


def main():
    """主函数"""
    parser = argparse.ArgumentParser(
        description='Jira Delivery Lifecycle - Axure原型解析工具',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
示例:
  # 从URL解析
  python parse_prototype.py \\
      --url http://172.16.10.52:8080/xxx.html \\
      --output analysis.md

  # 从本地文件解析
  python parse_prototype.py \\
      --file prototype.html \\
      --output analysis.md

  # 仅输出JSON格式
  python parse_prototype.py --url http://... --format json
        """
    )
    
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument('--url', '-u', help='原型页面URL')
    group.add_argument('--file', '-f', help='本地HTML文件路径')
    
    parser.add_argument('--output', '-o', help='输出文件路径 (默认: stdout)')
    parser.add_argument('--format', choices=['markdown', 'json'], default='markdown', 
                       help='输出格式 (默认: markdown)')
    parser.add_argument('--timeout', type=int, default=30, help='请求超时秒数 (默认: 30)')
    
    args = parser.parse_args()
    
    try:
        prototype_parser = PrototypeParser(timeout=args.timeout)
        
        # 获取并解析页面
        if args.url:
            page = parse_prototype_url(args.url)
            if not page:
                print("❌ 无法获取原型页面")
                sys.exit(1)
        else:
            page = parse_prototype_file(args.file)
        
        # 输出结果
        if args.format == 'json':
            output = json.dumps(page.to_dict(), ensure_ascii=False, indent=2)
        else:
            output = prototype_parser.generate_analysis_markdown(page)
            output = output.replace('__TIMESTAMP__', 
                                   __import__('datetime').datetime.now().strftime('%Y-%m-%d %H:%M:%S'))
        
        # 写入文件或输出到stdout
        if args.output:
            Path(args.output).write_text(output, encoding='utf-8')
            print(f"✅ 分析完成，结果保存到: {args.output}")
        else:
            print(output)
        
        # 打印统计摘要
        print(f"\n📊 解析统计:")
        print(f"   页面标题: {page.title}")
        print(f"   元素总数: {len(page.elements)}")
        print(f"   表单字段: {len(page.forms)}")
        print(f"   按钮: {len(page.buttons)}")
        print(f"   链接: {len(page.links)}")
        
    except FileNotFoundError:
        print(f"❌ 文件不存在: {args.file}")
        sys.exit(1)
    except Exception as e:
        print(f"❌ 解析失败: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)


if __name__ == '__main__':
    main()
