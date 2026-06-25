import os
import random
import threading
import time
from flask import Flask, render_template
from flask_socketio import SocketIO, emit, disconnect

PORT = int(os.environ.get("PORT", 3000))
app = Flask(__name__)
app.config['SECRET_KEY'] = 'tajny-klic'
socketio = SocketIO(app, cors_allowed_origins="*")

# Konštanty hry
GRID_SIZE = 6
BOARD_WIDTH = 600
BOARD_HEIGHT = 600
TICK_RATE = 100  # ms

# Herný stav
game_state = {
    'players': {},
    'food': {'x': random.randint(0, (BOARD_WIDTH // GRID_SIZE) - 1) * GRID_SIZE,
             'y': random.randint(0, (BOARD_HEIGHT // GRID_SIZE) - 1) * GRID_SIZE},
    'tick': 0
}

COLORS = ['#ffffff', '#00ff66', '#ff00ff', '#ffff00', '#00ffff', '#ff6600']
next_color_index = 0
player_counter = 0

def get_random_pos():
    return {
        'x': random.randint(0, (BOARD_WIDTH // GRID_SIZE) - 1) * GRID_SIZE,
        'y': random.randint(0, (BOARD_HEIGHT // GRID_SIZE) - 1) * GRID_SIZE
    }

def create_player():
    global next_color_index, player_counter
    player_counter += 1
    color = COLORS[next_color_index % len(COLORS)]
    next_color_index += 1
    
    start_pos = get_random_pos()
    player = {
        'id': f'player_{player_counter}',
        'snake': [start_pos],
        'direction': {'x': GRID_SIZE, 'y': 0},
        'next_direction': {'x': GRID_SIZE, 'y': 0},
        'color': color,
        'alive': True
    }
    return player

def check_collision(head, snake_segments, exclude_first=False):
    start = 1 if exclude_first else 0
    for i in range(start, len(snake_segments)):
        if head['x'] == snake_segments[i]['x'] and head['y'] == snake_segments[i]['y']:
            return True
    return False

def update_game():
    global game_state
    
    game_state['tick'] += 1
    
    # Update directions
    for player in game_state['players'].values():
        if player['alive']:
            player['direction'] = player['next_direction'].copy()
    
    # Calculate new heads and check collisions
    for player in game_state['players'].values():
        if not player['alive']:
            continue
            
        new_head = {
            'x': (player['snake'][0]['x'] + player['direction']['x']) % BOARD_WIDTH,
            'y': (player['snake'][0]['y'] + player['direction']['y']) % BOARD_HEIGHT
        }
        
        # Check collision with own body
        if check_collision(new_head, player['snake'], exclude_first=True):
            player['alive'] = False
            continue
        
        # Check collision with other snakes
        collision = False
        for other_player in game_state['players'].values():
            if other_player['id'] != player['id'] and check_collision(new_head, other_player['snake']):
                collision = True
                break
        
        if collision:
            player['alive'] = False
            continue
        
        # Move snake
        player['snake'].insert(0, new_head)
        
        # Check if ate food
        if new_head['x'] == game_state['food']['x'] and new_head['y'] == game_state['food']['y']:
            game_state['food'] = get_random_pos()
        else:
            player['snake'].pop()

@app.route('/')
def serve_game():
    return render_template('index.html')

@socketio.on('connect')
def handle_connect():
    player = create_player()
    player_id = player['id']
    game_state['players'][player_id] = player
    print(f"Player {player_id} connected. Total players: {len(game_state['players'])}")
    
    emit('init', {
        'player_id': player_id,
        'game_state': game_state,
        'grid_size': GRID_SIZE,
        'board_width': BOARD_WIDTH,
        'board_height': BOARD_HEIGHT
    })

@socketio.on('disconnect')
def handle_disconnect():
    print(f"Player disconnected. Total players: {len(game_state['players'])}")

@socketio.on('move')
def handle_move(data):
    player_id = data.get('player_id')
    direction = data.get('direction')
    
    if player_id in game_state['players']:
        player = game_state['players'][player_id]
        # Prevent reversing into self
        if not (direction['x'] == -player['direction']['x'] and direction['y'] == -player['direction']['y']):
            player['next_direction'] = direction

def game_loop():
    print("Game loop started!")
    while True:
        try:
            update_game()
            with app.app_context():
                socketio.emit('update', game_state, to=None)
            time.sleep(TICK_RATE / 1000.0)
        except Exception as e:
            print(f"Game loop error: {e}")
            time.sleep(0.1)

if __name__ == '__main__':
    print(f"Starting game server on port {PORT}...")
    
    # Start game loop in background thread
    game_thread = threading.Thread(target=game_loop, daemon=True)
    game_thread.start()
    
    print("Game thread started, launching Flask-SocketIO...")
    socketio.run(app, host='0.0.0.0', port=PORT, debug=False, allow_unsafe_werkzeug=True)
