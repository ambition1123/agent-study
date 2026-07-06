def heap_sort(arr):
    """堆排序（原地排序）"""
    n = len(arr)

    def _sink(i, heap_size):
        """下沉操作：将索引 i 的元素下沉到合适位置"""
        while True:
            largest = i
            left = 2 * i + 1
            right = 2 * i + 2

            if left < heap_size and arr[left] > arr[largest]:
                largest = left
            if right < heap_size and arr[right] > arr[largest]:
                largest = right
            if largest == i:
                break
            arr[i], arr[largest] = arr[largest], arr[i]
            i = largest

    # 建堆（从最后一个非叶子节点开始下沉）
    for i in range(n // 2 - 1, -1, -1):
        _sink(i, n)

    # 逐个将堆顶（最大值）放到末尾，再对剩余堆下沉
    for i in range(n - 1, 0, -1):
        arr[0], arr[i] = arr[i], arr[0]
        _sink(0, i)

    return arr


if __name__ == "__main__":
    # 简单测试
    test_cases = [
        [],
        [1],
        [3, 1, 2],
        [5, 3, 8, 6, 2, 7, 1, 4],
        [9, 8, 7, 6, 5],
        [1, 2, 3, 4, 5],
        [4, 4, 4, 4],
        [-3, 7, 0, -1, 5],
    ]
    for arr in test_cases:
        original = arr[:]
        result = heap_sort(arr)
        expected = sorted(original)
        status = "✅" if result == expected else "❌"
        print(f"{status} heap_sort({original!r}) => {result}")
