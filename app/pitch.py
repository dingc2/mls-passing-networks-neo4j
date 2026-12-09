import math

import plotly.graph_objects as go


def pitch():
    fig = go.Figure()
    line = dict(color="#90b3a1", width=1.2)
    for x0, x1, y0, y1 in [(0, 120, 0, 80), (0, 18, 18, 62), (102, 120, 18, 62),
                            (0, 6, 30, 50), (114, 120, 30, 50)]:
        fig.add_shape(type="rect", x0=x0, x1=x1, y0=y0, y1=y1, line=line)
    fig.add_shape(type="line", x0=60, x1=60, y0=0, y1=80, line=line)
    fig.add_shape(type="circle", x0=50, x1=70, y0=30, y1=50, line=line)
    fig.update_layout(plot_bgcolor="#174d40", paper_bgcolor="#174d40", height=475,
                      margin=dict(l=12, r=12, t=12, b=12), showlegend=False,
                      xaxis=dict(range=[-2, 122], visible=False, constrain="domain"),
                      yaxis=dict(range=[82, -2], visible=False, scaleanchor="x", scaleratio=1))
    return fig


def arrow(fig, start, end, label, width, color):
    x, y = start
    u, v = end
    angle = math.degrees(math.atan2(u - x, y - v))
    fig.add_trace(go.Scatter(
        x=[x, u], y=[y, v], mode="lines+markers", line=dict(color=color, width=width),
        marker=dict(symbol=["circle", "triangle-up"], angle=[0, angle],
                    size=[4, 9 + width], color=color),
        text=[label, label], hovertemplate="%{text}<extra></extra>",
    ))
