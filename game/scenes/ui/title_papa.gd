extends TextureRect

@onready var start_screen: StartScreen = owner as StartScreen

@onready var left_eye: TextureRect = $"../LeftEye"
@onready var right_eye: TextureRect = $"../RightEye"

@export var max_move: float = 8.0
@export var follow_speed: float = 7.0

@onready var quit_peek: TextureRect = $"../QuitPeek"
@onready var papa_hover_area: Control = $"../PapaHoverArea"

@export var quit_peek_distance: float = 90.0
@export var quit_peek_duration: float = 0.3

var quit_peek_origin: Vector2
var quit_peek_tween: Tween
var quit_peek_hovering := false

var left_origin: Vector2
var right_origin: Vector2


func _ready() -> void:
	left_origin = left_eye.position
	right_origin = right_eye.position

	left_eye.mouse_filter = Control.MOUSE_FILTER_IGNORE
	right_eye.mouse_filter = Control.MOUSE_FILTER_IGNORE
	
	quit_peek_origin = quit_peek.position
	quit_peek.show()

	papa_hover_area.mouse_entered.connect(_show_quit_peek)
	papa_hover_area.mouse_exited.connect(_check_quit_peek_hover)

	quit_peek.mouse_entered.connect(_show_quit_peek)
	quit_peek.mouse_exited.connect(_check_quit_peek_hover)
	
	quit_peek.gui_input.connect(_on_quit_peek_input)


func _process(delta: float) -> void:
	var mouse_pos := get_global_mouse_position()

	var left_center := left_eye.global_position + left_eye.size / 2.0
	var right_center := right_eye.global_position + right_eye.size / 2.0
	var eye_center := (left_center + right_center) / 2.0

	var direction := mouse_pos - eye_center

	if direction.length() > 0.001:
		direction = direction.normalized()

	var offset := direction * max_move

	var weight := 1.0 - exp(-follow_speed * delta)

	left_eye.position = left_eye.position.lerp(
		left_origin + offset,
		weight
	)

	right_eye.position = right_eye.position.lerp(
		right_origin + offset,
		weight
	)


func _show_quit_peek() -> void:
	if quit_peek_hovering:
		return

	quit_peek_hovering = true

	if quit_peek_tween and quit_peek_tween.is_running():
		quit_peek_tween.kill()

	quit_peek.show()

	quit_peek_tween = create_tween()
	quit_peek_tween.set_trans(Tween.TRANS_BACK)
	quit_peek_tween.set_ease(Tween.EASE_OUT)

	quit_peek_tween.tween_property(
		quit_peek,
		"position",
		quit_peek_origin + Vector2(0, -quit_peek_distance),
		quit_peek_duration
	)


func _hide_quit_peek() -> void:
	if not quit_peek_hovering:
		return
	
	quit_peek_hovering = false
	
	if quit_peek_tween and quit_peek_tween.is_running():
		quit_peek_tween.kill()
	
	quit_peek_tween = create_tween()
	quit_peek_tween.set_trans(Tween.TRANS_CUBIC)
	quit_peek_tween.set_ease(Tween.EASE_IN)
	
	quit_peek_tween.tween_property(
		quit_peek,
		"position",
		quit_peek_origin,
		quit_peek_duration
	)

func _on_quit_peek_input(event: InputEvent) -> void:
	if event is InputEventMouseButton:
		if event.button_index == MOUSE_BUTTON_LEFT and event.pressed:
			if quit_peek_hovering:
				quit_peek.accept_event()
				start_screen._on_quit_pressed()


func _check_quit_peek_hover() -> void:
	call_deferred("_update_quit_peek_hover")


func _update_quit_peek_hover() -> void:
	if not is_instance_valid(papa_hover_area):
		return

	if not is_instance_valid(quit_peek):
		return

	var mouse_pos := get_global_mouse_position()

	var on_papa := papa_hover_area.get_global_rect().has_point(mouse_pos)
	var on_quit := quit_peek.get_global_rect().has_point(mouse_pos)

	if on_papa or on_quit:
		_show_quit_peek()
	else:
		_hide_quit_peek()
