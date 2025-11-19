import flask
from dash import Dash, html, dcc
from dash.dependencies import Input, Output
import dash_bootstrap_components as dbc
import plotly.graph_objs as go

server = flask.Flask(__name__)
app = Dash(__name__, server=server, url_base_pathname='/', external_stylesheets=[dbc.themes.BOOTSTRAP])

# main.py 启动时将 data_collector 注入
data_collector = None

app.layout = dbc.Container([
    html.H2("ProVoice Driver State Dashboard", className='mt-4 mb-4 text-center'),
    dbc.Row([
        # 左侧：实时图像
        dbc.Col(
            html.Div([
                html.Img(id="live-image", style={ "width": "720px", "height": "auto", "border": "1px solid #333", "minHeight": "480px", "display": "block", "margin": "0 auto"}),
                html.Div(id="action-report", className="mt-3", style={"fontSize": "1.15rem", "color": "#246", "minHeight": "50px"}),
            ]),
            width=6,
            className="d-flex align-items-center",
            style={"minHeight": "760px"}
        ),
        # 右侧：数据面板
        dbc.Col([
            html.Div([
                html.Div([
                    html.Span("Last Updated: ", className='fw-bold'),
                    html.Span(id='update-timestamp', className='me-3'),
                ], className="mb-2"),
                html.Div("Fatigue Detection", className="fw-bold mb-2"),
                html.Div([
                    "Blink Count: ", html.Span(id='blink-count', className='me-3'),
                    "Yawn Count: ", html.Span(id='yawn-count', className='me-3'),
                    "PERCLOS: ", html.Span(id='perclos-score', className='me-3'),
                    "Fatigue: ", html.Span(id='drowsiness-status', className='me-3'),
                ], className="mb-3"),
                html.Hr(),
                html.Div("Gaze Detection", className="fw-bold mb-2"),
                html.Div([
                    "Gaze Score: ", html.Span(id='gaze-score', className='me-3'),
                    "Looking Away: ", html.Span(id='gaze-distracted', className='me-3'),
                ], className="mb-3"),
                html.Hr(),
                html.Div("Emotion Detection", className="fw-bold mb-2"),
                html.Div([
                    "Emotion: ", html.Span(id='emotion-label', className='me-3'),
                    "Confidence: ", html.Span(id='emotion-prob', className='me-3'),
                ], className="mb-3"),
                html.Hr(),
                html.Div("Distraction Detection", className="fw-bold mb-2"),
                html.Div([
                    html.Span("Phone: ", className='fw-bold'),
                    html.Span(id='phone-status', className='me-3'),
                    html.Span("Smoking: ", className='fw-bold'),
                    html.Span(id='smoke-status', className='me-3'),
                    html.Span("Drinking: ", className='fw-bold'),
                    html.Span(id='drink-status', className='me-3'),
                ], className="mb-2"),
                html.Div([
                    html.Span("Detected: ", className='fw-bold'),
                    html.Span(id='lab-status', className='me-3'),
                ], className="mb-3"),
                html.Hr(),
                html.Div("Heart Rate Trend", className="fw-bold mb-2", style={"fontSize": "1.1rem"}),
                dcc.Graph(id='hr-trend', style={'height': '250px'}),
                html.Hr(),
                html.Div([
                    html.Div("EYE Aspect Ratio:", className='fw-bold'),
                    html.Div(id='eye-ar', className='mb-2'),
                    html.Div("MOUTH Aspect Ratio:", className='fw-bold'),
                    html.Div(id='mouth-ar', className='mb-2'),
                ]),
            ], className='p-2')
        ], width=6)
    ]),
    dcc.Interval(id='update-interval', interval=100, n_intervals=0)
], fluid=True)

@app.callback(
    [
        Output('live-image', 'src'),
        Output('action-report', 'children'),
        Output('blink-count', 'children'),
        Output('yawn-count', 'children'),
        Output('perclos-score', 'children'),
        Output('drowsiness-status', 'children'),
        Output('phone-status', 'children'),
        Output('smoke-status', 'children'),
        Output('drink-status', 'children'),
        Output('lab-status', 'children'),
        Output('eye-ar', 'children'),
        Output('mouth-ar', 'children'),
        Output('gaze-score', 'children'),           
        Output('gaze-distracted', 'children'), 
        Output('emotion-label', 'children'),     
        Output('emotion-prob', 'children'),
        Output('hr-trend', 'figure'),
        Output('update-timestamp', 'children'),
    ],
    [Input('update-interval', 'n_intervals')]
)
def update_ui(n):
    if data_collector is None:
        return [None] + ["Waiting..."] * 17

    # 图像流
    img_b64 = data_collector.get_latest_frame()
    img_src = f"data:image/jpeg;base64,{img_b64}" if img_b64 else None

    # 数值
    data = data_collector.get_latest_data()
    if not data:
        return [img_src] + ["--"] * 17

    lab = data.get("lab", [])
    if isinstance(lab, str):
    # 有些情况下是 'face'，有些是 'f, a, c, e'
        if ',' in lab:
            lab = [x.strip() for x in lab.split(',')]
        else:
            lab = [lab.strip()]  # 只有一个单词时
    # 三类高亮
    phone = html.Span("Detected", style={'color': 'red'}) if "phone" in lab else html.Span("No", style={'color': 'black'})
    smoke = html.Span("Detected", style={'color': 'red'}) if "smoke" in lab else html.Span("No", style={'color': 'black'})
    drink = html.Span("Detected", style={'color': 'red'}) if "drink" in lab else html.Span("No", style={'color': 'black'})
    # 其余
    others = [x for x in lab if x not in ["phone", "smoke", "drink"]]
    lab_display = ", ".join(others) if others else "None"

    # 心率趋势图
    bpm_hist = getattr(data_collector, 'bpm_history', [])
    if bpm_hist:
        fig = go.Figure(go.Scatter(
            y=bpm_hist, mode='lines+markers', name='rPPG BPM'
        ))
        fig.update_layout(
            margin=dict(l=20, r=20, t=40, b=20),
            yaxis_title="BPM",
            xaxis_title="Frame",
            height=230,
        )
    else:
        fig = go.Figure()
     # gaze socre
    gaze_score = data.get("gaze_score", "--")
    gaze_distracted = data.get("gaze_distracted", False)
    gaze_display = str(gaze_score)
    gaze_distracted_display = html.Span("YES", style={'color': 'red'}) if gaze_distracted else html.Span("NO", style={'color': 'black'})
    
    # emotion detection
    emotion = data.get("emotion", "--")
    emotion_prob = "{:.2f}".format(data.get("emotion_prob", 0.0)) if data.get("emotion_prob", None) is not None else "--"
    update_time = data.get('timestamp', '--')

    action = data.get("last_action", {})  # 你需确保DataCollector每次采集后把action结果存到data['last_action']
    if action:
        # 你可以展示action的主要字段
        msg = f"LoA: {action.get('LoA', '--')}, Action: {action.get('action', '--')}, " \
              f"Level: {action.get('level', '--')}, Message: {action.get('message', '--')}"
        action_display = html.Div([
            html.Span(msg, style={'fontWeight': 'bold'})
        ])
    else:
        action_display = html.Span("No Action", style={'color': '#999'})

    fatigue_status = (
    html.Span("YES", style={"color": "red", "fontWeight": "bold"})
    if data.get("drowsiness_alert")
    else html.Span("NO", style={"color": "black"})
    )
    return [
        img_src,
        action_display,
        str(data.get("blink_count", "--")),
        str(data.get("yawn_count", "--")),
        str(data.get("perclos", "--")),
        fatigue_status,
        phone,
        smoke,
        drink,
        lab_display,
        str(data.get("eye_ar", "--")),
        str(data.get("mar", "--")),
        gaze_display,                   
        gaze_distracted_display,      
        str(emotion),
        str(emotion_prob),
        fig,
        update_time,

    ]
