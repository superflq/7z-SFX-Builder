# 窗口最小宽度修复报告（v3.2.0.6）

> 日期：2026-12-15　｜　问题：有页签看不到了　｜　结论：已修复并发布

## 问题现象

窗口按最小尺寸启动后，标签栏出现滚动箭头，最后一个页签「自解压文件」被隐藏。

## 根因（实测数据）

`ui/main_window.py::_fit_window_size()` 在构造函数中调用，此时窗口尚未 `show()`，
Qt 尚未按最终字体结算标签栏：

| 时刻 | `tabBar().sizeHint()` | 算出最小宽 | 标签栏实际需要 |
|---|---|---|---|
| 构造期（未 show） | 701 px | 741 px | — |
| show 之后 | 764 px | 804 px | 末页签 right=783 |

最小宽 741px < 标签栏所需 764px，末页签 `right=783 > bar.width=741`，
被滚动箭头藏起。非屏幕宽度截断（屏幕可用 1924px），也非字号改动的直接产物，
而是**测量时机过早**——v3.2.0.5 把正文调到 14px 后标签栏变宽，放大了这一既有缺陷。

## 修复

`ui/main_window.py`：

1. **字体度量兜底**：`bar_w` 取 `max(tabBar().sizeHint(), 逐项 QFontMetrics 文字宽 + 36px)`。
   36px = QSS `padding 16×2` + `margin-right 2` + `border 1×2`，构造期不依赖 show 也能算准。
2. **首帧精确重算**：构造末尾 `QTimer.singleShot(0, self._fit_window_size)`，
   按结算后的最终字体再算一次（show 后最小宽 804px）。

修复后实测：末页签 `right=763 ≤ bar.width=764`，**9 个页签全部一行可见，无滚动箭头**。

## 验证

- 全量回归 **263 passed + 17 subtests**（新增 1 条窗口宽度回归，无回归）。
- 新增 `tests/test_window_width.py`：show 后最小宽 ≥ 标签栏所需、末页签不越界。
- 真实窗口截图复核：9 页签完整显示。

## 经验

`QTabBar` 等控件的 `sizeHint()` 在窗口 `show()` 前未按最终字体结算，可能偏小几十 px。
布局尺寸计算要么延迟到首帧，要么用 `QFontMetrics` 手工兜底，不能只在构造期取 `sizeHint()`。
