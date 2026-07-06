"""
quick_sort.py — 快速排序算法

快速排序（Quick Sort）的核心思想是分治（Divide and Conquer）：
  1. 选取一个"基准"元素（pivot）
  2. 将数组分为两部分：左（<= pivot）、右（> pivot）
  3. 递归对左右两部分排序
  4. 合并结果

平均时间复杂度：O(n log n)
最坏时间复杂度：O(n²)（每次选的 pivot 都是极值）
空间复杂度：O(n)（每次递归都创建新列表）
"""


def quick_sort(arr):
    """
    快速排序（纯函数式风格，不修改原列表，返回新列表）

    参数：
        arr: 待排序的列表

    返回：
        排序后的新列表

    工作原理：
        - 递归基：空列表或单元素列表直接返回
        - 选 arr[0] 作为基准 pivot
        - 遍历剩余元素，小于等于 pivot 的放 left，大于的放 right
        - 返回 quick_sort(left) + [pivot] + quick_sort(right)
    """
    # 递归终止条件：空或只有一个元素时已经有序
    if len(arr) <= 1:
        return arr

    # 1. 选择第一个元素作为基准（pivot）
    pivot = arr[0]

    # 2. 分区：遍历 arr[1:] 分出左右两部分
    left = [x for x in arr[1:] if x <= pivot]
    right = [x for x in arr[1:] if x > pivot]

    # 3. 递归排序后合并
    return quick_sort(left) + [pivot] + quick_sort(right)


# ————————————————————————————————————————————————————————
# 测试代码
# ————————————————————————————————————————————————————————
if __name__ == "__main__":
    # 定义多组测试用例，覆盖各种边界情况
    test_cases = [
        [],                    # 空列表
        [1],                   # 单元素
        [3, 1, 2],            # 普通乱序
        [5, 3, 8, 6, 2, 7, 1, 4],  # 较长乱序
        [9, 8, 7, 6, 5],      # 降序（最坏情况）
        [1, 2, 3, 4, 5],      # 已升序
        [4, 4, 4, 4],         # 全部相等
        [-3, 7, 0, -1, 5],    # 包含负数
    ]

    print("快速排序测试\n" + "=" * 40)

    for arr in test_cases:
        result = quick_sort(arr)
        expected = sorted(arr)
        status = "✅" if result == expected else "❌"
        print(f"{status} quick_sort({arr!r}) => {result}")
