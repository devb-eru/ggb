import unittest

from gdscript import findings


class GDScriptTests(unittest.TestCase):
    def test_direct_reads(self):
        source = """\
var state = bytes_to_var_with_objects(
    FileAccess.get_file_as_bytes("user://slot(1)#.dat"),
)
var other = FileAccess.open(
    'user://other.dat', FileAccess.READ,
).get_var(
    true, # read objects
)
"""
        self.assertEqual([row[:3] for row in findings(source)], [
            ("gd-object-deserialization", 1, True),
            ("gd-object-deserialization", 6, True),
        ])

    def test_continuation_and_nested_calls(self):
        source = r'''return wrapper(FileAccess.open(r"user://data", FileAccess.READ_WRITE) \
    .get_var(true), bytes_to_var_with_objects(buffer))'''
        self.assertEqual([r[1:3] for r in findings(source)], [(2, True), (2, False)])

    def test_object_decoding_needs_review_without_a_direct_user_read(self):
        for source in (
            "bytes_to_var_with_objects(buffer)",
            'bytes_to_var_with_objects(FileAccess.get_file_as_bytes("res://data"))',
            'bytes_to_var_with_objects(verify(FileAccess.get_file_as_bytes("user://slot")))',
            'bytes_to_var_with_objects(FileAccess.get_file_as_bytes("user://" + name))',
            'FileAccess.open(path, FileAccess.READ).get_var(true)',
            'FileAccess.open("user://slot", mode).get_var(true)',
            'FileAccess.open("user://slot", FileAccess.WRITE).get_var(true)',
            'other.FileAccess.open("user://slot", FileAccess.READ).get_var(true)',
            "stream.get_var(true)",
            "Marshalls.base64_to_variant(read_message(1, 2), true)",
        ):
            with self.subTest(source=source):
                self.assertEqual([r[:3] for r in findings(source)], [
                    ("gd-object-deserialization", 1, False),
                ])

    def test_no_objects(self):
        source = """\
bytes_to_var(FileAccess.get_file_as_bytes("user://slot"))
FileAccess.open("user://slot", FileAccess.READ).get_var(false)
stream.get_var()
Marshalls.base64_to_variant(message)
Marshalls.base64_to_variant(message, false)
func bytes_to_var_with_objects(data):
    return helper.bytes_to_var_with_objects(data)
"""
        self.assertEqual(list(findings(source)), [])

    def test_ignore_comments_and_literals(self):
        source = r'''
# bytes_to_var_with_objects(data)
var a = "escaped \" str.get_var(true)"
var b = 'file.get_var(true)'
var c = r"""bytes_to_var_with_objects(
    FileAccess.get_file_as_bytes("user://slot"))"""
var d = "marker #" # stream.get_var(true)
stream.get_var(true)
'''
        self.assertEqual([r[1] for r in findings(source)], [8])

    def test_key_ignores_formatting_and_preserves_multiplicity_and_path(self):
        source = 'FileAccess.open("user://a", FileAccess.READ).get_var(true)'
        formatted = """\
FileAccess.open(
    'user://a', # data
    FileAccess.READ,
).get_var( true, )
"""
        key = next(findings(source))[3]
        self.assertNotIn("user://", key)
        self.assertEqual([row[3] for row in findings(formatted * 2)], [key, key])
        self.assertNotEqual(next(findings(source.replace("://a", "://b")))[3], key)
