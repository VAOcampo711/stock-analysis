"""Charts for price data and indicators.

Every function returns a figure and never displays it, so callers choose how to show it:
matplotlib/seaborn figures -> ``plt.show()`` or ``fig.savefig(path)`` (followed by ``plt.close(fig)``);
plotly figures -> ``fig.show()`` (opens a browser) or ``fig.write_html(path)``.

Expects the column names produced by ``src.indicators.add_indicators``. Panels and overlays
for indicators that aren't present (or are all NaN) are simply left out.
"""
import matplotlib.dates as mdates
import matplotlib.pyplot as plt
import pandas as pd
import plotly.graph_objects as go
import seaborn as sns
from matplotlib.colors import LinearSegmentedColormap
from matplotlib.figure import Figure

# Colourblind-checked categorical order; assign in this order.
SERIES_COLORS = ["#257de0", "#f47230", "#00b894", "#f2a600", "#ee7fac", "#008a17", "#6a4ce2", "#ec4647"]
UP_COLOR = "#257de0"     # diverging pair: blue for gains
DOWN_COLOR = "#ec4647"   # red for losses (avoids green/red, which colourblind readers confuse)
NEUTRAL_MARK = "#b5b5b5"
SURFACE = "#ffffff"
TEXT_PRIMARY = "#191919"
TEXT_SECONDARY = "#666666"
GRIDLINE = "#e7e7e7"
AXIS_LINE = "#c2c2c2"
LINE_WIDTH = 1.5  # points, ~2px on screen


def _style_axis(ax) -> None:
    ax.set_facecolor(SURFACE)
    for side in ("top", "right"):
        ax.spines[side].set_visible(False)
    for side in ("left", "bottom"):
        ax.spines[side].set_color(AXIS_LINE)
        ax.spines[side].set_linewidth(0.8)
    ax.tick_params(colors=TEXT_SECONDARY, labelsize=9, length=0, pad=6)
    ax.grid(axis="y", color=GRIDLINE, linewidth=0.8, linestyle="-")
    ax.set_axisbelow(True)
    ax.yaxis.label.set_color(TEXT_SECONDARY)


def _legend(ax) -> None:
    if len(ax.get_legend_handles_labels()[0]) < 2:
        return  # a single series is already named by the title / axis label
    legend = ax.legend(loc="upper left", frameon=False, fontsize=9, ncols=4, handlelength=1.6)
    for text in legend.get_texts():
        text.set_color(TEXT_SECONDARY)


def _label_line_ends(ax, ends: list[tuple[str, float, str]]) -> None:
    """Direct-label line endpoints with a dot and value, skipping labels that would collide.

    ``ends`` is ``(label, y, color)`` in priority order; a skipped label is still in the legend.
    Call after the figure layout is final: the gap is measured against the axis's height on the page.
    """
    lines = ax.get_lines()
    if not lines:
        return
    fontsize = 9
    x = lines[0].get_xdata()[-1]
    y_min, y_max = ax.get_ylim()
    axis_height_pt = ax.get_position().height * ax.figure.get_figheight() * 72
    min_gap = (y_max - y_min) * (fontsize * 1.4) / axis_height_pt  # one line of text plus padding
    placed: list[float] = []
    for label, y, color in ends:
        if pd.isna(y):
            continue
        ax.plot([x], [y], marker="o", markersize=6, color=color,
                markeredgecolor=SURFACE, markeredgewidth=1.5, zorder=5)
        if any(abs(y - p) < min_gap for p in placed):
            continue
        placed.append(y)
        ax.annotate(f"{label} {y:,.2f}", xy=(x, y), xytext=(10, 0), textcoords="offset points",
                    va="center", fontsize=fontsize, color=TEXT_PRIMARY, annotation_clip=False)


def _has_values(data: pd.DataFrame, col: str) -> bool:
    # bool(): numpy.bool_ adds as logical OR (True + True == True), which breaks panel counting.
    return bool(col in data.columns and data[col].notna().any())


def _ma_columns(data: pd.DataFrame) -> list[str]:
    # A moving average longer than the period fetched is all NaN; leave it out of the plot and legend.
    return [c for c in data.columns if c.startswith(("SMA_", "EMA_")) and _has_values(data, c)]


def _plot_rsi_panel(ax, data: pd.DataFrame, rsi_col: str) -> None:
    for level in (30, 70):
        ax.axhline(level, color=AXIS_LINE, linewidth=0.8)
    ax.plot(data.index, data[rsi_col], color=SERIES_COLORS[0], linewidth=LINE_WIDTH)
    ax.set_ylim(0, 100)
    ax.set_yticks([30, 70])
    ax.set_ylabel(rsi_col.replace("_", " "))
    ax.grid(False)


def _plot_macd_panel(ax, data: pd.DataFrame) -> None:
    if _has_values(data, "MACD_hist"):
        ax.bar(data.index, data["MACD_hist"], width=0.8, color=NEUTRAL_MARK, label="Histogram")
    ax.axhline(0, color=AXIS_LINE, linewidth=0.8)
    ax.plot(data.index, data["MACD"], color=SERIES_COLORS[0], linewidth=LINE_WIDTH, label="MACD")
    if _has_values(data, "MACD_signal"):
        ax.plot(data.index, data["MACD_signal"], color=SERIES_COLORS[1], linewidth=LINE_WIDTH,
                label="Signal")
    ax.set_ylabel("MACD")
    _legend(ax)


def plot_technical_chart(data: pd.DataFrame, symbol: str) -> Figure:
    """Price with moving averages and Bollinger Bands, plus RSI and MACD panels when they have data."""
    if data.empty:
        raise ValueError("Cannot plot an empty DataFrame.")

    rsi_col = next((c for c in data.columns if c.startswith("RSI_") and _has_values(data, c)), None)
    has_rsi = rsi_col is not None
    has_macd = _has_values(data, "MACD")
    ratios = [3] + [1] * (int(has_rsi) + int(has_macd))
    fig_height = 3 + 2.2 * len(ratios)

    fig, axes = plt.subplots(len(ratios), 1, figsize=(12, fig_height), sharex=True,
                             gridspec_kw={"height_ratios": ratios, "hspace": 0.12})
    axes_list = list(axes) if len(ratios) > 1 else [axes]
    fig.patch.set_facecolor(SURFACE)
    for ax in axes_list:
        _style_axis(ax)

    # Price panel
    price_ax = axes_list[0]
    price_ax.plot(data.index, data["Close"], color=SERIES_COLORS[0], linewidth=LINE_WIDTH, label="Close")
    ends = [("Close", data["Close"].iloc[-1], SERIES_COLORS[0])]
    for i, col in enumerate(_ma_columns(data), start=1):
        color = SERIES_COLORS[i % len(SERIES_COLORS)]
        label = col.replace("_", " ")
        price_ax.plot(data.index, data[col], color=color, linewidth=LINE_WIDTH, label=label)
        ends.append((label, data[col].iloc[-1], color))
    if _has_values(data, "BB_lower") and _has_values(data, "BB_upper"):
        price_ax.fill_between(data.index, data["BB_lower"], data["BB_upper"], color=SERIES_COLORS[0],
                              alpha=0.10, linewidth=0, label="Bollinger Bands")
    price_ax.set_ylabel("Price ($)")
    _legend(price_ax)
    start, end = data.index[0].date(), data.index[-1].date()
    price_ax.set_title(f"{symbol}  ·  {start} to {end}", loc="left", fontsize=13,
                       color=TEXT_PRIMARY, pad=28)

    panel = 1
    if has_rsi and rsi_col is not None:
        _plot_rsi_panel(axes_list[panel], data, rsi_col)
        panel += 1
    if has_macd:
        _plot_macd_panel(axes_list[panel], data)

    if len(data) == 1 and isinstance(data.index, pd.DatetimeIndex):
        day = data.index[0]
        axes_list[-1].set_xlim(day - pd.Timedelta(days=1), day + pd.Timedelta(days=1))

    locator = mdates.AutoDateLocator()
    axes_list[-1].xaxis.set_major_locator(locator)
    axes_list[-1].xaxis.set_major_formatter(mdates.ConciseDateFormatter(locator))
    # Reserve fixed vertical margins in inches so the title fits even on 1-panel charts.
    fig.subplots_adjust(left=0.07, right=0.88, top=1.0 - 0.9 / fig_height, bottom=0.6 / fig_height)
    _label_line_ends(price_ax, ends)
    return fig


def plot_correlation_heatmap(corr: pd.DataFrame) -> Figure:
    """Heatmap of a correlation matrix, e.g. from ``indicators.returns_correlation``."""
    cmap = LinearSegmentedColormap.from_list(
        "red_gray_blue", ["#b8292a", DOWN_COLOR, "#efefef", UP_COLOR, "#1757ac"])
    size = max(4.0, 0.9 * len(corr) + 2)
    fig, ax = plt.subplots(figsize=(size + 1.2, size))
    fig.patch.set_facecolor(SURFACE)
    sns.heatmap(corr, ax=ax, cmap=cmap, vmin=-1, vmax=1, center=0, square=True,
                annot=True, fmt=".2f", annot_kws={"fontsize": 9},
                linewidths=2, linecolor=SURFACE,
                cbar_kws={"label": "Correlation of daily returns", "shrink": 0.8})
    ax.tick_params(colors=TEXT_SECONDARY, labelsize=10, length=0)
    ax.set_xlabel("")
    ax.set_ylabel("")
    cbar = ax.collections[0].colorbar
    cbar.outline.set_visible(False)
    cbar.ax.tick_params(colors=TEXT_SECONDARY, labelsize=9, length=0)
    cbar.ax.yaxis.label.set_color(TEXT_SECONDARY)
    ax.set_title("Daily return correlation", loc="left", fontsize=13, color=TEXT_PRIMARY, pad=12)
    fig.tight_layout()
    return fig


def plot_candlestick(data: pd.DataFrame, symbol: str) -> go.Figure:
    """Interactive candlestick chart with any SMA/EMA overlays, with hover readouts per day."""
    if data.empty:
        raise ValueError("Cannot plot an empty DataFrame.")

    fig = go.Figure()
    fig.add_trace(go.Candlestick(
        x=data.index, open=data["Open"], high=data["High"], low=data["Low"], close=data["Close"],
        name=symbol,
        increasing={"line": {"color": UP_COLOR, "width": 1}, "fillcolor": UP_COLOR},
        decreasing={"line": {"color": DOWN_COLOR, "width": 1}, "fillcolor": DOWN_COLOR},
    ))
    # Slots 1 and 8 (blue, red) are taken by the candles, so overlays cycle through slots 2..7.
    overlay_colors = SERIES_COLORS[1:-1]
    for i, col in enumerate(_ma_columns(data)):
        fig.add_trace(go.Scatter(
            x=data.index, y=data[col], mode="lines", name=col.replace("_", " "),
            line={"color": overlay_colors[i % len(overlay_colors)], "width": 2},
        ))

    xaxis: dict[str, object] = {
        "rangeslider": {"visible": False},
        "showgrid": False,
        "linecolor": AXIS_LINE,
    }
    if isinstance(data.index, pd.DatetimeIndex) and not (data.index.dayofweek >= 5).any():
        xaxis["rangebreaks"] = [{"bounds": ["sat", "mon"]}]

    fig.update_layout(
        title={"text": f"{symbol} daily prices", "x": 0.01, "font": {"color": TEXT_PRIMARY}},
        template="plotly_white",
        paper_bgcolor=SURFACE, plot_bgcolor=SURFACE,
        font={"family": "system-ui, -apple-system, Segoe UI, sans-serif", "color": TEXT_SECONDARY},
        hovermode="x unified",
        xaxis=xaxis,
        yaxis={"title": "Price ($)", "gridcolor": GRIDLINE, "zeroline": False},
        legend={"orientation": "h", "y": 1.02, "yanchor": "bottom", "x": 0, "xanchor": "left"},
        margin={"l": 60, "r": 30, "t": 80, "b": 40},
    )
    return fig
