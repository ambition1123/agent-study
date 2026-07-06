"""
规划执行器：处理任务规划、用户审核、执行、反思的完整流程。
"""

import json
from typing import Optional, Dict, List


class ExecutionPlan:
    """结构化的执行计划"""

    def __init__(self, plan_data: dict):
        self.analysis = plan_data.get("task_analysis", "")
        self.subtasks = plan_data.get("subtasks", [])
        self.status = {}  # {'task_id': 'pending|executing|done|failed'}

    def get_summary(self) -> str:
        """生成给用户审核的摘要"""
        summary = f"\n【任务分析】\n{self.analysis}\n"
        summary += "\n【执行计划】\n"

        for i, task in enumerate(self.subtasks, 1):
            task_id = task.get("id", f"task_{i}")
            name = task.get("name", "未命名")
            desc = task.get("description", "")
            confidence = task.get("confidence", 0.5)
            complexity = task.get("estimated_complexity", "medium")
            depends = task.get("depends_on", [])
            can_parallel = task.get("can_parallelize", False)
            reason = task.get("reason", "")

            deps_text = "无" if not depends else ", ".join(depends)
            parallel_text = "✓ 可并行" if can_parallel else "✗ 顺序执行"
            confidence_bar = "█" * int(confidence * 10) + "░" * (10 - int(confidence * 10))

            summary += f"""
  [{task_id}] {name}
      描述：{desc}
      复杂度：{complexity}
      置信度：{confidence_bar} {confidence:.0%}
      执行方式：{parallel_text}
      依赖任务：{deps_text}
      理由：{reason}
"""

        return summary

    def get_high_risk_tasks(self) -> List[dict]:
        """找出信心不足的任务（< 70%）"""
        return [t for t in self.subtasks if t.get("confidence", 0) < 0.7]

    def get_task_order(self) -> List[str]:
        """获取合理的执行顺序（考虑依赖）"""
        order = []
        remaining = {t.get("id", f"task_{i}"): t for i, t in enumerate(self.subtasks)}

        while remaining:
            # 找没有未完成依赖的任务
            ready = []
            for task_id, task in remaining.items():
                deps = task.get("depends_on", [])
                if all(d in order or d not in remaining for d in deps):
                    ready.append(task_id)

            if not ready:
                # 有循环依赖
                break

            order.extend(sorted(ready))
            for task_id in ready:
                del remaining[task_id]

        return order

    def to_dict(self) -> dict:
        return {
            "analysis": self.analysis,
            "subtasks": self.subtasks
        }


def review_plan_interactive(plan: ExecutionPlan, on_event=None) -> Optional[ExecutionPlan]:
    """用户交互式审核计划"""

    # 显示计划摘要
    summary = plan.get_summary()
    print(summary)

    # 检查高风险任务
    high_risk = plan.get_high_risk_tasks()
    if high_risk:
        print(f"\n⚠️  【风险提示】以下 {len(high_risk)} 个任务置信度较低（<70%）：")
        for task in high_risk:
            conf = task.get("confidence", 0)
            print(f"     - [{task.get('id')}] {task.get('name')} ({conf:.0%})")
        print("  建议：确认这些任务的描述是否准确，或要求 agent 重新分析。")

    # 用户选择
    while True:
        print(f"\n{'-' * 60}")
        print("【审核选项】")
        print("  (a) 接受计划，开始执行")
        print("  (m) 修改计划（删除/合并/调整任务）")
        print("  (r) 让 agent 重新分析和规划")
        print("  (c) 取消，不执行任何操作")
        print(f"{'-' * 60}")

        choice = input("\n你 › ").strip().lower()

        if choice == 'a':
            print(f"\n✓ 计划已确认，准备执行")
            return plan

        elif choice == 'm':
            plan = modify_plan_interactive(plan)
            print(plan.get_summary())

        elif choice == 'r':
            print(f"\n↻ 返回让 agent 重新分析...")
            return None

        elif choice == 'c':
            print(f"\n✗ 已取消")
            raise KeyboardInterrupt("用户取消")

        else:
            print("❌ 选项无效，请重新选择")


def modify_plan_interactive(plan: ExecutionPlan) -> ExecutionPlan:
    """允许用户修改计划"""

    while True:
        print(f"\n【修改计划】")
        print("  (1) 删除任务")
        print("  (2) 调整任务依赖")
        print("  (3) 合并任务")
        print("  (4) 返回上级菜单")

        choice = input("选择 › ").strip()

        if choice == '1':
            # 删除任务
            print("\n可删除的任务：")
            for task in plan.subtasks:
                print(f"  - [{task.get('id')}] {task.get('name')}")
            task_id = input("输入要删除的任务 ID › ").strip()
            plan.subtasks = [t for t in plan.subtasks if t.get('id') != task_id]
            print(f"✓ 已删除 {task_id}")

        elif choice == '2':
            # 调整依赖
            print("\n调整任务依赖关系")
            task_id = input("输入要调整的任务 ID › ").strip()
            deps_str = input("输入新的依赖任务（用逗号分隔，留空为无依赖） › ").strip()
            deps = [d.strip() for d in deps_str.split(',') if d.strip()]

            for task in plan.subtasks:
                if task.get('id') == task_id:
                    task['depends_on'] = deps
                    print(f"✓ 已更新 {task_id} 的依赖为：{deps}")

        elif choice == '3':
            # 合并任务
            print("\n合并任务")
            print("选择要合并的两个任务:")
            for task in plan.subtasks:
                print(f"  - [{task.get('id')}] {task.get('name')}")
            id1 = input("第一个任务 ID › ").strip()
            id2 = input("第二个任务 ID › ").strip()
            merged_name = input("合并后的任务名称 › ").strip()

            task1 = next((t for t in plan.subtasks if t.get('id') == id1), None)
            task2 = next((t for t in plan.subtasks if t.get('id') == id2), None)

            if task1 and task2:
                merged = {
                    'id': id1,
                    'name': merged_name,
                    'description': f"{task1.get('description', '')} + {task2.get('description', '')}",
                    'depends_on': list(set(task1.get('depends_on', []) + task2.get('depends_on', []))),
                    'can_parallelize': False,
                    'confidence': min(task1.get('confidence', 0.5), task2.get('confidence', 0.5)),
                    'estimated_complexity': 'complex'
                }
                plan.subtasks = [t for t in plan.subtasks if t.get('id') not in [id1, id2]]
                plan.subtasks.append(merged)
                print(f"✓ 已合并为 {merged_name}")

        elif choice == '4':
            return plan

        else:
            print("❌ 选项无效")

    return plan


def execute_plan_step_by_step(plan: ExecutionPlan, messages: list,
                              approve, on_event, loop_module) -> Dict[str, str]:
    """按计划逐步执行任务"""

    from . import config

    results = {}
    task_order = plan.get_task_order()

    print(f"\n【开始执行】共 {len(plan.subtasks)} 个任务\n")

    for idx, task_id in enumerate(task_order, 1):
        task = next((t for t in plan.subtasks if t.get('id') == task_id), None)
        if not task:
            continue

        task_name = task.get('name', '未命名任务')
        task_desc = task.get('description', '')
        depends = task.get('depends_on', [])

        # 检查依赖是否完成
        if depends:
            pending = [d for d in depends if results.get(d) != '✓ 完成']
            if pending:
                print(f"\n⏳ [{idx}/{len(task_order)}] 跳过 {task_id}，等待依赖：{', '.join(pending)}")
                continue

        print(f"\n▶ [{idx}/{len(task_order)}] 执行任务：{task_name}")
        print(f"   描述：{task_desc}")

        # 构建任务消息
        task_prompt = f"""请完成以下任务：

【任务】{task_name}
【描述】{task_desc}
【复杂度】{task.get('estimated_complexity', 'medium')}

请按照这个任务的要求操作，使用必要的工具完成。"""

        # 创建子任务消息列表
        sub_messages = [{"role": "user", "content": task_prompt}]

        # 执行任务
        try:
            print(f"   处理中...")
            loop_module.run_turn(sub_messages, approve=approve, on_event=on_event)
            results[task_id] = "✓ 完成"
            print(f"   ✓ 任务完成")
        except KeyboardInterrupt:
            results[task_id] = "✗ 用户中断"
            print(f"   ✗ 任务被用户中断")
            raise
        except Exception as e:
            results[task_id] = f"✗ 失败：{str(e)[:50]}"
            print(f"   ✗ 任务失败：{e}")

    return results


def reflect_and_summarize(plan: ExecutionPlan, execution_results: Dict[str, str]) -> str:
    """执行后的总结和反思"""

    summary = "\n【执行总结】\n"

    completed = sum(1 for r in execution_results.values() if r.startswith("✓"))
    failed = sum(1 for r in execution_results.values() if r.startswith("✗"))
    total = len(execution_results)

    summary += f"总任务数：{total}\n"
    summary += f"完成：{completed} ✓\n"
    summary += f"失败：{failed} ✗\n"

    if failed > 0:
        summary += f"\n【失败的任务】\n"
        for task_id, result in execution_results.items():
            if result.startswith("✗"):
                task = next((t for t in plan.subtasks if t.get('id') == task_id), None)
                if task:
                    summary += f"  - [{task_id}] {task.get('name', '？')}\n"
                    summary += f"    原因：{result}\n"

    return summary
