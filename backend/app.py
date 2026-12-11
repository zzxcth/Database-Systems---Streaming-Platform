from flask import Flask, jsonify
from flask_cors import CORS
from routes import api

app = Flask(__name__)
CORS(app, resources={r'/api/*': {'origins': ['http://localhost:5173', 'http://127.0.0.1:5173']}})
app.register_blueprint(api, url_prefix='/api')

@app.errorhandler(404)
def not_found(error):
    return jsonify(error='Resource not found'), 404

if __name__ == '__main__':
    app.run(host='127.0.0.1', port=5001, debug=True)
