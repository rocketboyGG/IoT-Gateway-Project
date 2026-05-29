import ssl
from flask import Flask, request, jsonify, render_template 
from flask_sqlalchemy import SQLAlchemy

app = Flask(__name__)
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///logs.db'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
db = SQLAlchemy(app)

class Log(db.Model):
    __tablename__ = 'logs'
    id        = db.Column(db.Integer, primary_key=True)
    timestamp = db.Column(db.Text, nullable=False)
    source    = db.Column(db.Text, nullable=False)
    message   = db.Column(db.Text, nullable=False)
    priority  = db.Column(db.Integer)
    mac       = db.Column(db.Text)
    ip        = db.Column(db.Text)

@app.route('/')
def overview():
    page     = request.args.get('page', 1, type=int)
    search   = request.args.get('search', '')
    query = Log.query.order_by(Log.timestamp.desc())

    if search:
        query = query.filter(Log.message.ilike(f'%{search}%'))

    pagination = query.paginate(page=page, per_page=25, error_out=False)

    return render_template('overview.html',
        logs       = pagination.items,
        pagination = pagination
    )

@app.route('/send_logs', methods=['POST'])
def send_logs():
    data = request.get_json()
    print(data)
    if not data:
        return jsonify({'error': 'No data received'}), 400
    logs = [
        Log(
            timestamp = entry[0],
            source    = entry[1],
            message   = entry[2],
            priority  = entry[3],
            mac       = entry[4],
            ip        = entry[5],
        )
        for entry in data
    ]
    db.session.add_all(logs)
    db.session.commit()
    return jsonify({'received': len(data)}), 200


if __name__ == '__main__':
    context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    context.verify_mode = ssl.CERT_REQUIRED
    context.load_cert_chain(
        r'certs\server.crt',
        r'certs\server.key'
    )
    context.load_verify_locations(r'certs\flask_ca.crt')
    print("Starting Flask on https://0.0.0.0:5000")
    with app.app_context():
        db.create_all()
    app.run(host='0.0.0.0', port=5000, ssl_context=context)