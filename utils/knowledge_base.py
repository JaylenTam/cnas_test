import os
import json
from datetime import datetime


class KnowledgeBase:
    def __init__(self):
        self.rules_dir = 'knowledge_base'
        os.makedirs(self.rules_dir, exist_ok=True)
        self.rules_file = os.path.join(self.rules_dir, 'rules.json')

        # 初始化规则文件
        if not os.path.exists(self.rules_file):
            with open(self.rules_file, 'w', encoding='utf-8') as f:
                json.dump([], f)

    def add_rule(self, rule_name, rule_content):
        """添加规则"""
        try:
            rules = self.list_rules()
            new_rule = {
                'id': len(rules) + 1,
                'name': rule_name,
                'content': rule_content,
                'created_at': datetime.now().isoformat()
            }
            rules.append(new_rule)

            with open(self.rules_file, 'w', encoding='utf-8') as f:
                json.dump(rules, f, ensure_ascii=False, indent=2)

            return True
        except Exception as e:
            print(f"添加规则失败: {str(e)}")
            return False

    def list_rules(self):
        """列出所有规则"""
        try:
            with open(self.rules_file, 'r', encoding='utf-8') as f:
                return json.load(f)
        except:
            return []

    def get_rule(self, rule_id):
        """获取特定规则"""
        rules = self.list_rules()
        for rule in rules:
            if rule['id'] == rule_id:
                return rule
        return None

    def update_rule(self, rule_id, rule_name, rule_content):
        """更新规则"""
        try:
            rules = self.list_rules()
            for rule in rules:
                if rule['id'] == rule_id:
                    rule['name'] = rule_name
                    rule['content'] = rule_content
                    break

            with open(self.rules_file, 'w', encoding='utf-8') as f:
                json.dump(rules, f, ensure_ascii=False, indent=2)

            return True
        except:
            return False

    def delete_rule(self, rule_id):
        """删除规则"""
        try:
            rules = self.list_rules()
            rules = [rule for rule in rules if rule['id'] != rule_id]

            with open(self.rules_file, 'w', encoding='utf-8') as f:
                json.dump(rules, f, ensure_ascii=False, indent=2)

            return True
        except:
            return False