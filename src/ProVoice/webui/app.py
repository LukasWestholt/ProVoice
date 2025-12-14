import asyncio

import flask
from dash import Dash, html, dcc
import dash_bootstrap_components as dbc
from flask_socketio import SocketIO

from ProVoice.data_collector import DataCollector

server = flask.Flask(__name__)
socketio = SocketIO(server, cors_allowed_origins="*", async_mode="aiohttp")

connected_clients = set()

# main.py 启动时将 data_collector 注入
data_collector: DataCollector | None = None

external_scripts = [
    'https://cdn.socket.io/4.7.2/socket.io.min.js',
    'https://cdn.plot.ly/plotly-3.3.1.min.js'
]

app = Dash(__name__, server=server, external_stylesheets=[dbc.themes.BOOTSTRAP], external_scripts=external_scripts)

app.layout = dbc.Container([
    html.H2("ProVoice Driver State Dashboard", className='mt-4 mb-4 text-center'),
    dbc.Row([
        dbc.Col([
            html.Img(id="live-image", style={"width": "720px", "height": "auto", "border": "1px solid #333",
                                             "minHeight": "480px", "display": "block", "margin": "0 auto"}),
            html.Div(id="action-report", className="mt-3", style={"fontSize": "1.15rem", "color": "#246", "minHeight": "50px"}),
        ], width=6, className="d-flex align-items-center", style={"minHeight": "760px"}),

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
], fluid=True)

async def emit_data_periodically():
    while True:
        if data_collector is None:
            continue

        # 图像流
        img_b64 = data_collector.get_latest_frame()
        img_src = f"data:image/jpeg;base64,{img_b64}" if img_b64 else None

        # 数值
        latest_data = data_collector.get_latest_data()
        if latest_data is None:
            continue

        latest_data = latest_data.copy()
        latest_data['frame'] = img_src

        for sid in connected_clients:
            socketio.emit('new_data', latest_data, to=sid)
            print(sid, "emitted", "latest_data")
        await asyncio.sleep(0.02)

asyncio.create_task(emit_data_periodically())

@socketio.on('connect')
def connect(sid):
    connected_clients.add(sid)

@socketio.on('disconnect')
def disconnect(sid):
    connected_clients.discard(sid)

if __name__ == "__main__":
    socketio.run(server, host="0.0.0.0", port=8050)
