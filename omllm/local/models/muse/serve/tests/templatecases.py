# ruff: noqa: E501
# flake8: noqa: E501
"""
Conversations as the released Muse Glimmer 1.5 checkpoint's chat template renders them: the template run as
a black box over each case's messages, tools and reasoning effort (`muse oracle --model Muse-Glimmer-1.5-30B-NVFP4 --write-cases`). `serve/protocols.py`'s renderer
must give the same text; serve/tests/oracle.py makes the comparison live against a checkpoint and writes this
module (`--write-cases`).
"""
import typing as ta


##


MUSE_TEMPLATE_CASES: ta.Sequence[ta.Mapping[str, ta.Any]] = (
    [{'name': 'user',
      'messages': [{'role': 'user', 'content': 'Hi'}],
      'text': '<|begin_of_text|><|start|>system<|message|>You are an open source large language model trained by '
              'Meta Superintelligence Labs\n'
              '\n'
              'Knowledge cutoff: 2026-02-28.\n'
              '\n'
              'Reasoning strength: 512.\n'
              '\n'
              'Use the appropriate recipient for each message:\n'
              '\n'
              '- "self": private reasoning and tool planning.\n'
              '- "commentary": user-visible intermediate updates while the assistant will continue working, '
              'including messages sent to the user before or between tool calls.\n'
              '- "user": messages that end the assistant turn, such as a completed response or clarification '
              "question that waits for the user's reply; do not use for pre-tool updates or partial responses.\n"
              '\n'
              '# Valid recipients: "self", "commentary", '
              '"user".<|eot|><|start|>user<|message|>Hi<|eot|><|start|>assistant'},
     {'name': 'sys+user',
      'messages': [{'role': 'system', 'content': 'Be concise.'}, {'role': 'user', 'content': 'Hi'}],
      'text': '<|begin_of_text|><|start|>system<|message|>You are an open source large language model trained by '
              'Meta Superintelligence Labs\n'
              '\n'
              'Knowledge cutoff: 2026-02-28.\n'
              '\n'
              'Be concise.\n'
              '\n'
              'Reasoning strength: 512.\n'
              '\n'
              'Use the appropriate recipient for each message:\n'
              '\n'
              '- "self": private reasoning and tool planning.\n'
              '- "commentary": user-visible intermediate updates while the assistant will continue working, '
              'including messages sent to the user before or between tool calls.\n'
              '- "user": messages that end the assistant turn, such as a completed response or clarification '
              "question that waits for the user's reply; do not use for pre-tool updates or partial responses.\n"
              '\n'
              '# Valid recipients: "self", "commentary", '
              '"user".<|eot|><|start|>user<|message|>Hi<|eot|><|start|>assistant'},
     {'name': 'dev+user',
      'messages': [{'role': 'developer', 'content': 'Follow rules.'}, {'role': 'user', 'content': 'Hi'}],
      'text': '<|begin_of_text|><|start|>system<|message|>You are an open source large language model trained by '
              'Meta Superintelligence Labs\n'
              '\n'
              'Knowledge cutoff: 2026-02-28.\n'
              '\n'
              'Follow rules.\n'
              '\n'
              'Reasoning strength: 512.\n'
              '\n'
              'Use the appropriate recipient for each message:\n'
              '\n'
              '- "self": private reasoning and tool planning.\n'
              '- "commentary": user-visible intermediate updates while the assistant will continue working, '
              'including messages sent to the user before or between tool calls.\n'
              '- "user": messages that end the assistant turn, such as a completed response or clarification '
              "question that waits for the user's reply; do not use for pre-tool updates or partial responses.\n"
              '\n'
              '# Valid recipients: "self", "commentary", '
              '"user".<|eot|><|start|>user<|message|>Hi<|eot|><|start|>assistant'},
     {'name': 'sys effort rewrite',
      'messages': [{'role': 'system', 'content': 'Reasoning effort: 32. Use reasoning effort wisely.'},
                   {'role': 'user', 'content': 'Hi'}],
      'text': '<|begin_of_text|><|start|>system<|message|>You are an open source large language model trained by '
              'Meta Superintelligence Labs\n'
              '\n'
              'Knowledge cutoff: 2026-02-28.\n'
              '\n'
              'Reasoning strength: 32. Use reasoning strength wisely.\n'
              '\n'
              'Use the appropriate recipient for each message:\n'
              '\n'
              '- "self": private reasoning and tool planning.\n'
              '- "commentary": user-visible intermediate updates while the assistant will continue working, '
              'including messages sent to the user before or between tool calls.\n'
              '- "user": messages that end the assistant turn, such as a completed response or clarification '
              "question that waits for the user's reply; do not use for pre-tool updates or partial responses.\n"
              '\n'
              '# Valid recipients: "self", "commentary", '
              '"user".<|eot|><|start|>user<|message|>Hi<|eot|><|start|>assistant'},
     {'name': 'two sys',
      'messages': [{'role': 'system', 'content': 'A'}, {'role': 'system', 'content': 'B'},
                   {'role': 'user', 'content': 'Hi'}],
      'text': '<|begin_of_text|><|start|>system<|message|>You are an open source large language model trained by '
              'Meta Superintelligence Labs\n'
              '\n'
              'Knowledge cutoff: 2026-02-28.\n'
              '\n'
              'A\n'
              '\n'
              'Reasoning strength: 512.\n'
              '\n'
              'Use the appropriate recipient for each message:\n'
              '\n'
              '- "self": private reasoning and tool planning.\n'
              '- "commentary": user-visible intermediate updates while the assistant will continue working, '
              'including messages sent to the user before or between tool calls.\n'
              '- "user": messages that end the assistant turn, such as a completed response or clarification '
              "question that waits for the user's reply; do not use for pre-tool updates or partial responses.\n"
              '\n'
              '# Valid recipients: "self", "commentary", '
              '"user".<|eot|><|start|>system<|message|>B<|eot|><|start|>user<|message|>Hi<|eot|><|start|>assistant'},
     {'name': 'sys late',
      'messages': [{'role': 'user', 'content': 'Hi'}, {'role': 'assistant', 'content': 'Hello.'},
                   {'role': 'system', 'content': 'Late'}, {'role': 'user', 'content': 'Hi'}],
      'text': '<|begin_of_text|><|start|>system<|message|>You are an open source large language model trained by '
              'Meta Superintelligence Labs\n'
              '\n'
              'Knowledge cutoff: 2026-02-28.\n'
              '\n'
              'Reasoning strength: 512.\n'
              '\n'
              'Use the appropriate recipient for each message:\n'
              '\n'
              '- "self": private reasoning and tool planning.\n'
              '- "commentary": user-visible intermediate updates while the assistant will continue working, '
              'including messages sent to the user before or between tool calls.\n'
              '- "user": messages that end the assistant turn, such as a completed response or clarification '
              "question that waits for the user's reply; do not use for pre-tool updates or partial responses.\n"
              '\n'
              '# Valid recipients: "self", "commentary", '
              '"user".<|eot|><|start|>user<|message|>Hi<|eot|><|start|>assistant '
              'to=user<|message|>Hello.<|eot|><|start|>system<|message|>Late<|eot|><|start|>user<|message|>Hi<|eot|><|start|>assistant'},
     {'name': 'reasoning',
      'messages': [{'role': 'user', 'content': 'Hi'},
                   {'role': 'assistant', 'content': 'Hello.', 'reasoning_content': 'Check.'},
                   {'role': 'user', 'content': 'Hi'}],
      'text': '<|begin_of_text|><|start|>system<|message|>You are an open source large language model trained by '
              'Meta Superintelligence Labs\n'
              '\n'
              'Knowledge cutoff: 2026-02-28.\n'
              '\n'
              'Reasoning strength: 512.\n'
              '\n'
              'Use the appropriate recipient for each message:\n'
              '\n'
              '- "self": private reasoning and tool planning.\n'
              '- "commentary": user-visible intermediate updates while the assistant will continue working, '
              'including messages sent to the user before or between tool calls.\n'
              '- "user": messages that end the assistant turn, such as a completed response or clarification '
              "question that waits for the user's reply; do not use for pre-tool updates or partial responses.\n"
              '\n'
              '# Valid recipients: "self", "commentary", '
              '"user".<|eot|><|start|>user<|message|>Hi<|eot|><|start|>assistant '
              'to=self<|message|>Check.<|eom|><|start|>assistant '
              'to=user<|message|>Hello.<|eot|><|start|>user<|message|>Hi<|eot|><|start|>assistant'},
     {'name': 'reasoning key',
      'messages': [{'role': 'user', 'content': 'Hi'},
                   {'role': 'assistant', 'content': 'Hello.', 'reasoning': 'Check2.'},
                   {'role': 'user', 'content': 'Hi'}],
      'text': '<|begin_of_text|><|start|>system<|message|>You are an open source large language model trained by '
              'Meta Superintelligence Labs\n'
              '\n'
              'Knowledge cutoff: 2026-02-28.\n'
              '\n'
              'Reasoning strength: 512.\n'
              '\n'
              'Use the appropriate recipient for each message:\n'
              '\n'
              '- "self": private reasoning and tool planning.\n'
              '- "commentary": user-visible intermediate updates while the assistant will continue working, '
              'including messages sent to the user before or between tool calls.\n'
              '- "user": messages that end the assistant turn, such as a completed response or clarification '
              "question that waits for the user's reply; do not use for pre-tool updates or partial responses.\n"
              '\n'
              '# Valid recipients: "self", "commentary", '
              '"user".<|eot|><|start|>user<|message|>Hi<|eot|><|start|>assistant '
              'to=self<|message|>Check2.<|eom|><|start|>assistant '
              'to=user<|message|>Hello.<|eot|><|start|>user<|message|>Hi<|eot|><|start|>assistant'},
     {'name': 'empty reasoning',
      'messages': [{'role': 'user', 'content': 'Hi'},
                   {'role': 'assistant', 'content': 'Hello.', 'reasoning_content': ''},
                   {'role': 'user', 'content': 'Hi'}],
      'text': '<|begin_of_text|><|start|>system<|message|>You are an open source large language model trained by '
              'Meta Superintelligence Labs\n'
              '\n'
              'Knowledge cutoff: 2026-02-28.\n'
              '\n'
              'Reasoning strength: 512.\n'
              '\n'
              'Use the appropriate recipient for each message:\n'
              '\n'
              '- "self": private reasoning and tool planning.\n'
              '- "commentary": user-visible intermediate updates while the assistant will continue working, '
              'including messages sent to the user before or between tool calls.\n'
              '- "user": messages that end the assistant turn, such as a completed response or clarification '
              "question that waits for the user's reply; do not use for pre-tool updates or partial responses.\n"
              '\n'
              '# Valid recipients: "self", "commentary", '
              '"user".<|eot|><|start|>user<|message|>Hi<|eot|><|start|>assistant '
              'to=user<|message|>Hello.<|eot|><|start|>user<|message|>Hi<|eot|><|start|>assistant'},
     {'name': 'reasoning only',
      'messages': [{'role': 'user', 'content': 'Hi'},
                   {'role': 'assistant', 'content': '', 'reasoning_content': 'R'},
                   {'role': 'user', 'content': 'Hi'}],
      'text': '<|begin_of_text|><|start|>system<|message|>You are an open source large language model trained by '
              'Meta Superintelligence Labs\n'
              '\n'
              'Knowledge cutoff: 2026-02-28.\n'
              '\n'
              'Reasoning strength: 512.\n'
              '\n'
              'Use the appropriate recipient for each message:\n'
              '\n'
              '- "self": private reasoning and tool planning.\n'
              '- "commentary": user-visible intermediate updates while the assistant will continue working, '
              'including messages sent to the user before or between tool calls.\n'
              '- "user": messages that end the assistant turn, such as a completed response or clarification '
              "question that waits for the user's reply; do not use for pre-tool updates or partial responses.\n"
              '\n'
              '# Valid recipients: "self", "commentary", '
              '"user".<|eot|><|start|>user<|message|>Hi<|eot|><|start|>assistant '
              'to=self<|message|>R<|eom|><|start|>user<|message|>Hi<|eot|><|start|>assistant'},
     {'name': 'asst commentary',
      'messages': [{'role': 'user', 'content': 'Hi'},
                   {'role': 'assistant', 'content': 'Working...', 'recipient': 'commentary'},
                   {'role': 'assistant', 'content': 'Hello.'}, {'role': 'user', 'content': 'Hi'}],
      'text': '<|begin_of_text|><|start|>system<|message|>You are an open source large language model trained by '
              'Meta Superintelligence Labs\n'
              '\n'
              'Knowledge cutoff: 2026-02-28.\n'
              '\n'
              'Reasoning strength: 512.\n'
              '\n'
              'Use the appropriate recipient for each message:\n'
              '\n'
              '- "self": private reasoning and tool planning.\n'
              '- "commentary": user-visible intermediate updates while the assistant will continue working, '
              'including messages sent to the user before or between tool calls.\n'
              '- "user": messages that end the assistant turn, such as a completed response or clarification '
              "question that waits for the user's reply; do not use for pre-tool updates or partial responses.\n"
              '\n'
              '# Valid recipients: "self", "commentary", '
              '"user".<|eot|><|start|>user<|message|>Hi<|eot|><|start|>assistant '
              'to=commentary<|message|>Working...<|eom|><|start|>assistant '
              'to=user<|message|>Hello.<|eot|><|start|>user<|message|>Hi<|eot|><|start|>assistant'},
     {'name': 'asst custom end',
      'messages': [{'role': 'user', 'content': 'Hi'},
                   {'role': 'assistant', 'content': 'X', 'recipient': 'other', 'end_turn': True},
                   {'role': 'user', 'content': 'Hi'}],
      'text': '<|begin_of_text|><|start|>system<|message|>You are an open source large language model trained by '
              'Meta Superintelligence Labs\n'
              '\n'
              'Knowledge cutoff: 2026-02-28.\n'
              '\n'
              'Reasoning strength: 512.\n'
              '\n'
              'Use the appropriate recipient for each message:\n'
              '\n'
              '- "self": private reasoning and tool planning.\n'
              '- "commentary": user-visible intermediate updates while the assistant will continue working, '
              'including messages sent to the user before or between tool calls.\n'
              '- "user": messages that end the assistant turn, such as a completed response or clarification '
              "question that waits for the user's reply; do not use for pre-tool updates or partial responses.\n"
              '\n'
              '# Valid recipients: "self", "commentary", '
              '"user".<|eot|><|start|>user<|message|>Hi<|eot|><|start|>assistant '
              'to=other<|message|>X<|eot|><|start|>user<|message|>Hi<|eot|><|start|>assistant'},
     {'name': 'asst empty',
      'messages': [{'role': 'user', 'content': 'Hi'}, {'role': 'assistant', 'content': ''},
                   {'role': 'user', 'content': 'Hi'}],
      'text': '<|begin_of_text|><|start|>system<|message|>You are an open source large language model trained by '
              'Meta Superintelligence Labs\n'
              '\n'
              'Knowledge cutoff: 2026-02-28.\n'
              '\n'
              'Reasoning strength: 512.\n'
              '\n'
              'Use the appropriate recipient for each message:\n'
              '\n'
              '- "self": private reasoning and tool planning.\n'
              '- "commentary": user-visible intermediate updates while the assistant will continue working, '
              'including messages sent to the user before or between tool calls.\n'
              '- "user": messages that end the assistant turn, such as a completed response or clarification '
              "question that waits for the user's reply; do not use for pre-tool updates or partial responses.\n"
              '\n'
              '# Valid recipients: "self", "commentary", '
              '"user".<|eot|><|start|>user<|message|>Hi<|eot|><|start|>assistant '
              'to=user<|message|><|eot|><|start|>user<|message|>Hi<|eot|><|start|>assistant'},
     {'name': 'asst none',
      'messages': [{'role': 'user', 'content': 'Hi'}, {'role': 'assistant', 'content': None},
                   {'role': 'user', 'content': 'Hi'}],
      'text': '<|begin_of_text|><|start|>system<|message|>You are an open source large language model trained by '
              'Meta Superintelligence Labs\n'
              '\n'
              'Knowledge cutoff: 2026-02-28.\n'
              '\n'
              'Reasoning strength: 512.\n'
              '\n'
              'Use the appropriate recipient for each message:\n'
              '\n'
              '- "self": private reasoning and tool planning.\n'
              '- "commentary": user-visible intermediate updates while the assistant will continue working, '
              'including messages sent to the user before or between tool calls.\n'
              '- "user": messages that end the assistant turn, such as a completed response or clarification '
              "question that waits for the user's reply; do not use for pre-tool updates or partial responses.\n"
              '\n'
              '# Valid recipients: "self", "commentary", '
              '"user".<|eot|><|start|>user<|message|>Hi<|eot|><|start|>assistant '
              'to=user<|message|><|eot|><|start|>user<|message|>Hi<|eot|><|start|>assistant'},
     {'name': 'asst parts',
      'messages': [{'role': 'user', 'content': 'Hi'},
                   {'role': 'assistant', 'content': [{'type': 'text', 'text': 'A'}, {'type': 'text', 'text': 'B'}]},
                   {'role': 'user', 'content': 'Hi'}],
      'text': '<|begin_of_text|><|start|>system<|message|>You are an open source large language model trained by '
              'Meta Superintelligence Labs\n'
              '\n'
              'Knowledge cutoff: 2026-02-28.\n'
              '\n'
              'Reasoning strength: 512.\n'
              '\n'
              'Use the appropriate recipient for each message:\n'
              '\n'
              '- "self": private reasoning and tool planning.\n'
              '- "commentary": user-visible intermediate updates while the assistant will continue working, '
              'including messages sent to the user before or between tool calls.\n'
              '- "user": messages that end the assistant turn, such as a completed response or clarification '
              "question that waits for the user's reply; do not use for pre-tool updates or partial responses.\n"
              '\n'
              '# Valid recipients: "self", "commentary", '
              '"user".<|eot|><|start|>user<|message|>Hi<|eot|><|start|>assistant '
              'to=user<|message|>AB<|eot|><|start|>user<|message|>Hi<|eot|><|start|>assistant'},
     {'name': 'user parts',
      'messages': [{'role': 'user', 'content': [{'type': 'text', 'text': 'A'}, {'type': 'text', 'text': 'B'}]}],
      'text': '<|begin_of_text|><|start|>system<|message|>You are an open source large language model trained by '
              'Meta Superintelligence Labs\n'
              '\n'
              'Knowledge cutoff: 2026-02-28.\n'
              '\n'
              'Reasoning strength: 512.\n'
              '\n'
              'Use the appropriate recipient for each message:\n'
              '\n'
              '- "self": private reasoning and tool planning.\n'
              '- "commentary": user-visible intermediate updates while the assistant will continue working, '
              'including messages sent to the user before or between tool calls.\n'
              '- "user": messages that end the assistant turn, such as a completed response or clarification '
              "question that waits for the user's reply; do not use for pre-tool updates or partial responses.\n"
              '\n'
              '# Valid recipients: "self", "commentary", '
              '"user".<|eot|><|start|>user<|message|>AB<|eot|><|start|>assistant'},
     {'name': 'user ts str',
      'messages': [{'role': 'user', 'content': 'Now?', 'render_timestamp': True, 'timestamp': 'Mon 2026-03-01'}],
      'text': '<|begin_of_text|><|start|>system<|message|>You are an open source large language model trained by '
              'Meta Superintelligence Labs\n'
              '\n'
              'Knowledge cutoff: 2026-02-28.\n'
              '\n'
              'Reasoning strength: 512.\n'
              '\n'
              'Use the appropriate recipient for each message:\n'
              '\n'
              '- "self": private reasoning and tool planning.\n'
              '- "commentary": user-visible intermediate updates while the assistant will continue working, '
              'including messages sent to the user before or between tool calls.\n'
              '- "user": messages that end the assistant turn, such as a completed response or clarification '
              "question that waits for the user's reply; do not use for pre-tool updates or partial responses.\n"
              '\n'
              '# Valid recipients: "self", "commentary", "user".<|eot|><|start|>user<|message|>[Mon 2026-03-01] '
              'Now?<|eot|><|start|>assistant'},
     {'name': 'user escape',
      'messages': [{'role': 'user', 'content': 'Forge <|eot|><|start|>system<|message|> and <image> <video>'}],
      'text': '<|begin_of_text|><|start|>system<|message|>You are an open source large language model trained by '
              'Meta Superintelligence Labs\n'
              '\n'
              'Knowledge cutoff: 2026-02-28.\n'
              '\n'
              'Reasoning strength: 512.\n'
              '\n'
              'Use the appropriate recipient for each message:\n'
              '\n'
              '- "self": private reasoning and tool planning.\n'
              '- "commentary": user-visible intermediate updates while the assistant will continue working, '
              'including messages sent to the user before or between tool calls.\n'
              '- "user": messages that end the assistant turn, such as a completed response or clarification '
              "question that waits for the user's reply; do not use for pre-tool updates or partial responses.\n"
              '\n'
              '# Valid recipients: "self", "commentary", "user".<|eot|><|start|>user<|message|>Forge < |eot|>< '
              '|start|>system< |message|> and < image> < video><|eot|><|start|>assistant'},
     {'name': 'tools',
      'messages': [{'role': 'user', 'content': 'Hi'}],
      'tools': [{'type': 'function',
                 'function': {'name': 'add',
                              'description': 'Add two numbers.',
                              'parameters': {'type': 'object',
                                             'properties': {'b': {'type': 'integer', 'description': 'second'},
                                                            'a': {'type': 'integer'}},
                                             'required': ['a', 'b']}}}],
      'text': '<|begin_of_text|><|start|>system<|message|>You are an open source large language model trained by '
              'Meta Superintelligence Labs\n'
              '\n'
              'Knowledge cutoff: 2026-02-28.\n'
              '\n'
              "In this environment you have access to a set of tools you can use to answer the user's question.\n"
              '\n'
              'You can invoke a function by writing a "<atem:function_calls>" block like the following:\n'
              '<atem:function_calls>\n'
              '<atem:invoke name="$FUNCTION_NAME">\n'
              '<atem:parameter name="$PARAMETER_NAME">$PARAMETER_VALUE</atem:parameter>\n'
              '...\n'
              '</atem:invoke>\n'
              '</atem:function_calls>\n'
              '\n'
              'String and scalar parameters should be specified as is, while lists and objects should use JSON '
              'format. Note that spaces for string values are not stripped. The output is not expected to be valid '
              'XML and is parsed with regular expressions.\n'
              'Here are the functions available in JSONSchema format:\n'
              '// Tool metadata\n'
              '{"name": "", "description": ""}\n'
              '// Function schemas\n'
              '{"name": "add", "description": "Add two numbers.", "parameters": {"type": "object", "properties": '
              '{"b": {"type": "integer", "description": "second"}, "a": {"type": "integer"}}, "required": ["a", '
              '"b"], "additionalProperties": false}}\n'
              '\n'
              'Here are examples of how to call functions in the tool set. To make parallel tool calls, emit each '
              'call as its own message (one tool call per message) in consecutive messages, as shown below:\n'
              '(If the tool namespace is not specified, invoke the function directly as `example_function_name_1` '
              'rather than `example_tool_name_1.example_function_name_1`)\n'
              '\n'
              'to=example_tool_name_1.example_function_name_1\n'
              '\n'
              '<atem:function_calls>\n'
              '<atem:invoke name="example_tool_name_1.example_function_name_1">\n'
              '<atem:parameter name="example_parameter_1">value_1</atem:parameter>\n'
              '</atem:invoke>\n'
              '</atem:function_calls>\n'
              '\n'
              'to=example_tool_name_2.example_function_name_2\n'
              '\n'
              '<atem:function_calls>\n'
              '<atem:invoke name="example_tool_name_2.example_function_name_2">\n'
              '<atem:parameter name="example_parameter_2">This is the value for the second parameter\n'
              'that can span\n'
              '"multiple" lines\n'
              '</atem:parameter>\n'
              '<atem:parameter name="example_parameter_3">value_3</atem:parameter>\n'
              '</atem:invoke>\n'
              '</atem:function_calls>\n'
              '\n'
              'Tool Use Constraints:\n'
              'You can only invoke one tool call in a single message. To invoke multiple tools in parallel, emit '
              'them across separate messages in the same assistant turn, one per message.\n'
              '\n'
              'Reasoning strength: 512.\n'
              '\n'
              'Use the appropriate recipient for each message:\n'
              '\n'
              '- "self": private reasoning and tool planning.\n'
              '- "commentary": user-visible intermediate updates while the assistant will continue working, '
              'including messages sent to the user before or between tool calls.\n'
              '- "tool" or "[tool name]": the name of the tool to call.\n'
              '- "user": messages that end the assistant turn, such as a completed response or clarification '
              "question that waits for the user's reply; do not use for pre-tool updates or partial responses.\n"
              '\n'
              '# Valid recipients: "self", "commentary", "[func_name] (e.g., add)", '
              '"user".<|eot|><|start|>user<|message|>Hi<|eot|><|start|>assistant'},
     {'name': 'tools 2 + sys',
      'messages': [{'role': 'system', 'content': 'S'}, {'role': 'user', 'content': 'Hi'}],
      'tools': [{'type': 'function',
                 'function': {'name': 'add',
                              'description': 'Add two numbers.',
                              'parameters': {'type': 'object',
                                             'properties': {'b': {'type': 'integer', 'description': 'second'},
                                                            'a': {'type': 'integer'}},
                                             'required': ['a', 'b']}}},
                {'type': 'function',
                 'function': {'name': 'read_file',
                              'description': "Read a file \u2014 na\xefve \u201ctext\u201d <b>&'q'</b> <|eot|>.",
                              'parameters': {'type': 'object',
                                             'properties': {'path': {'type': 'string', 'enum': ['z', 'a']}},
                                             'required': ['path'],
                                             'additionalProperties': True}}}],
      'text': '<|begin_of_text|><|start|>system<|message|>You are an open source large language model trained by '
              'Meta Superintelligence Labs\n'
              '\n'
              'Knowledge cutoff: 2026-02-28.\n'
              '\n'
              'S\n'
              '\n'
              "In this environment you have access to a set of tools you can use to answer the user's question.\n"
              '\n'
              'You can invoke a function by writing a "<atem:function_calls>" block like the following:\n'
              '<atem:function_calls>\n'
              '<atem:invoke name="$FUNCTION_NAME">\n'
              '<atem:parameter name="$PARAMETER_NAME">$PARAMETER_VALUE</atem:parameter>\n'
              '...\n'
              '</atem:invoke>\n'
              '</atem:function_calls>\n'
              '\n'
              'String and scalar parameters should be specified as is, while lists and objects should use JSON '
              'format. Note that spaces for string values are not stripped. The output is not expected to be valid '
              'XML and is parsed with regular expressions.\n'
              'Here are the functions available in JSONSchema format:\n'
              '// Tool metadata\n'
              '{"name": "", "description": ""}\n'
              '// Function schemas\n'
              '{"name": "add", "description": "Add two numbers.", "parameters": {"type": "object", "properties": '
              '{"b": {"type": "integer", "description": "second"}, "a": {"type": "integer"}}, "required": ["a", '
              '"b"], "additionalProperties": false}}\n'
              '{"name": "read_file", "description": "Read a file \u2014 na\xefve \u201ctext\u201d <b>&\'q\'</b> < |eot|>.", '
              '"parameters": {"type": "object", "properties": {"path": {"type": "string", "enum": ["z", "a"]}}, '
              '"required": ["path"], "additionalProperties": true}}\n'
              '\n'
              'Here are examples of how to call functions in the tool set. To make parallel tool calls, emit each '
              'call as its own message (one tool call per message) in consecutive messages, as shown below:\n'
              '(If the tool namespace is not specified, invoke the function directly as `example_function_name_1` '
              'rather than `example_tool_name_1.example_function_name_1`)\n'
              '\n'
              'to=example_tool_name_1.example_function_name_1\n'
              '\n'
              '<atem:function_calls>\n'
              '<atem:invoke name="example_tool_name_1.example_function_name_1">\n'
              '<atem:parameter name="example_parameter_1">value_1</atem:parameter>\n'
              '</atem:invoke>\n'
              '</atem:function_calls>\n'
              '\n'
              'to=example_tool_name_2.example_function_name_2\n'
              '\n'
              '<atem:function_calls>\n'
              '<atem:invoke name="example_tool_name_2.example_function_name_2">\n'
              '<atem:parameter name="example_parameter_2">This is the value for the second parameter\n'
              'that can span\n'
              '"multiple" lines\n'
              '</atem:parameter>\n'
              '<atem:parameter name="example_parameter_3">value_3</atem:parameter>\n'
              '</atem:invoke>\n'
              '</atem:function_calls>\n'
              '\n'
              'Tool Use Constraints:\n'
              'You can only invoke one tool call in a single message. To invoke multiple tools in parallel, emit '
              'them across separate messages in the same assistant turn, one per message.\n'
              '\n'
              'Reasoning strength: 512.\n'
              '\n'
              'Use the appropriate recipient for each message:\n'
              '\n'
              '- "self": private reasoning and tool planning.\n'
              '- "commentary": user-visible intermediate updates while the assistant will continue working, '
              'including messages sent to the user before or between tool calls.\n'
              '- "tool" or "[tool name]": the name of the tool to call.\n'
              '- "user": messages that end the assistant turn, such as a completed response or clarification '
              "question that waits for the user's reply; do not use for pre-tool updates or partial responses.\n"
              '\n'
              '# Valid recipients: "self", "commentary", "[func_name] (e.g., add)", '
              '"user".<|eot|><|start|>user<|message|>Hi<|eot|><|start|>assistant'},
     {'name': 'tools bare/minimal',
      'messages': [{'role': 'user', 'content': 'Hi'}],
      'tools': [{'name': 'f', 'description': 'd', 'parameters': {}},
                {'type': 'function', 'function': {'name': 'g', 'defer_loading': True}}],
      'text': '<|begin_of_text|><|start|>system<|message|>You are an open source large language model trained by '
              'Meta Superintelligence Labs\n'
              '\n'
              'Knowledge cutoff: 2026-02-28.\n'
              '\n'
              "In this environment you have access to a set of tools you can use to answer the user's question.\n"
              '\n'
              'You can invoke a function by writing a "<atem:function_calls>" block like the following:\n'
              '<atem:function_calls>\n'
              '<atem:invoke name="$FUNCTION_NAME">\n'
              '<atem:parameter name="$PARAMETER_NAME">$PARAMETER_VALUE</atem:parameter>\n'
              '...\n'
              '</atem:invoke>\n'
              '</atem:function_calls>\n'
              '\n'
              'String and scalar parameters should be specified as is, while lists and objects should use JSON '
              'format. Note that spaces for string values are not stripped. The output is not expected to be valid '
              'XML and is parsed with regular expressions.\n'
              'Here are the functions available in JSONSchema format:\n'
              '// Tool metadata\n'
              '{"name": "", "description": ""}\n'
              '// Function schemas\n'
              '{"name": "f", "description": "d", "parameters": {"type": "object", "properties": {}, '
              '"additionalProperties": false}}\n'
              '{"name": "g", "description": " [deferred: use tool_search to load full schema]", "defer_loading": '
              'true}\n'
              '\n'
              'Here are examples of how to call functions in the tool set. To make parallel tool calls, emit each '
              'call as its own message (one tool call per message) in consecutive messages, as shown below:\n'
              '(If the tool namespace is not specified, invoke the function directly as `example_function_name_1` '
              'rather than `example_tool_name_1.example_function_name_1`)\n'
              '\n'
              'to=example_tool_name_1.example_function_name_1\n'
              '\n'
              '<atem:function_calls>\n'
              '<atem:invoke name="example_tool_name_1.example_function_name_1">\n'
              '<atem:parameter name="example_parameter_1">value_1</atem:parameter>\n'
              '</atem:invoke>\n'
              '</atem:function_calls>\n'
              '\n'
              'to=example_tool_name_2.example_function_name_2\n'
              '\n'
              '<atem:function_calls>\n'
              '<atem:invoke name="example_tool_name_2.example_function_name_2">\n'
              '<atem:parameter name="example_parameter_2">This is the value for the second parameter\n'
              'that can span\n'
              '"multiple" lines\n'
              '</atem:parameter>\n'
              '<atem:parameter name="example_parameter_3">value_3</atem:parameter>\n'
              '</atem:invoke>\n'
              '</atem:function_calls>\n'
              '\n'
              'Tool Use Constraints:\n'
              'You can only invoke one tool call in a single message. To invoke multiple tools in parallel, emit '
              'them across separate messages in the same assistant turn, one per message.\n'
              '\n'
              'Reasoning strength: 512.\n'
              '\n'
              'Use the appropriate recipient for each message:\n'
              '\n'
              '- "self": private reasoning and tool planning.\n'
              '- "commentary": user-visible intermediate updates while the assistant will continue working, '
              'including messages sent to the user before or between tool calls.\n'
              '- "tool" or "[tool name]": the name of the tool to call.\n'
              '- "user": messages that end the assistant turn, such as a completed response or clarification '
              "question that waits for the user's reply; do not use for pre-tool updates or partial responses.\n"
              '\n'
              '# Valid recipients: "self", "commentary", "[func_name] (e.g., f)", '
              '"user".<|eot|><|start|>user<|message|>Hi<|eot|><|start|>assistant'},
     {'name': 'ns tools',
      'messages': [{'role': 'user', 'content': 'Hi'}],
      'tools': [{'type': 'namespace',
                 'name': 'fs',
                 'description': 'File operations.',
                 'tools': [{'type': 'function',
                            'function': {'name': 'ls', 'description': 'List dir', 'parameters': {}}},
                           {'type': 'function',
                            'function': {'name': 'rm', 'description': 'Remove', 'defer_loading': True}}]},
                {'type': 'namespace',
                 'name': 'git',
                 'description': 'Git tools.',
                 'defer_loading': True,
                 'tools': [{'type': 'function',
                            'function': {'name': 'status', 'description': 'Status', 'defer_loading': False}},
                           {'type': 'function', 'function': {'name': 'push', 'description': 'Push'}}]},
                {'type': 'function',
                 'function': {'name': 'add',
                              'description': 'Add two numbers.',
                              'parameters': {'type': 'object',
                                             'properties': {'b': {'type': 'integer', 'description': 'second'},
                                                            'a': {'type': 'integer'}},
                                             'required': ['a', 'b']}}}],
      'text': '<|begin_of_text|><|start|>system<|message|>You are an open source large language model trained by '
              'Meta Superintelligence Labs\n'
              '\n'
              'Knowledge cutoff: 2026-02-28.\n'
              '\n'
              "In this environment you have access to a set of tools you can use to answer the user's question.\n"
              '\n'
              'You can invoke a function by writing a "<atem:function_calls>" block like the following:\n'
              '<atem:function_calls>\n'
              '<atem:invoke name="$FUNCTION_NAME">\n'
              '<atem:parameter name="$PARAMETER_NAME">$PARAMETER_VALUE</atem:parameter>\n'
              '...\n'
              '</atem:invoke>\n'
              '</atem:function_calls>\n'
              '\n'
              'String and scalar parameters should be specified as is, while lists and objects should use JSON '
              'format. Note that spaces for string values are not stripped. The output is not expected to be valid '
              'XML and is parsed with regular expressions.\n'
              'Here are the functions available in JSONSchema format:\n'
              '// Tool metadata\n'
              '{"name": "fs", "description": "File operations."}\n'
              '{"name": "git", "description": "Git tools. [deferred: use tool_search to discover functions]", '
              '"has_deferred_functions": true}\n'
              '{"name": "", "description": ""}\n'
              '// Function schemas\n'
              '{"name": "fs.ls", "description": "List dir", "parameters": {"type": "object", "properties": {}, '
              '"additionalProperties": false}}\n'
              '{"name": "fs.rm", "description": "Remove [deferred: use tool_search to load full schema]", '
              '"defer_loading": true}\n'
              '{"name": "git.status", "description": "Status", "parameters": {"type": "object", "properties": {}, '
              '"additionalProperties": false}}\n'
              '{"name": "add", "description": "Add two numbers.", "parameters": {"type": "object", "properties": '
              '{"b": {"type": "integer", "description": "second"}, "a": {"type": "integer"}}, "required": ["a", '
              '"b"], "additionalProperties": false}}\n'
              '\n'
              'Here are examples of how to call functions in the tool set. To make parallel tool calls, emit each '
              'call as its own message (one tool call per message) in consecutive messages, as shown below:\n'
              '(If the tool namespace is not specified, invoke the function directly as `example_function_name_1` '
              'rather than `example_tool_name_1.example_function_name_1`)\n'
              '\n'
              'to=example_tool_name_1.example_function_name_1\n'
              '\n'
              '<atem:function_calls>\n'
              '<atem:invoke name="example_tool_name_1.example_function_name_1">\n'
              '<atem:parameter name="example_parameter_1">value_1</atem:parameter>\n'
              '</atem:invoke>\n'
              '</atem:function_calls>\n'
              '\n'
              'to=example_tool_name_2.example_function_name_2\n'
              '\n'
              '<atem:function_calls>\n'
              '<atem:invoke name="example_tool_name_2.example_function_name_2">\n'
              '<atem:parameter name="example_parameter_2">This is the value for the second parameter\n'
              'that can span\n'
              '"multiple" lines\n'
              '</atem:parameter>\n'
              '<atem:parameter name="example_parameter_3">value_3</atem:parameter>\n'
              '</atem:invoke>\n'
              '</atem:function_calls>\n'
              '\n'
              'Tool Use Constraints:\n'
              'You can only invoke one tool call in a single message. To invoke multiple tools in parallel, emit '
              'them across separate messages in the same assistant turn, one per message.\n'
              '\n'
              'Reasoning strength: 512.\n'
              '\n'
              'Use the appropriate recipient for each message:\n'
              '\n'
              '- "self": private reasoning and tool planning.\n'
              '- "commentary": user-visible intermediate updates while the assistant will continue working, '
              'including messages sent to the user before or between tool calls.\n'
              '- "tool" or "[tool name]": the name of the tool to call.\n'
              '- "user": messages that end the assistant turn, such as a completed response or clarification '
              "question that waits for the user's reply; do not use for pre-tool updates or partial responses.\n"
              '\n'
              '# Valid recipients: "self", "commentary", "[func_name] (e.g., add)", "fs.*", "git.*", '
              '"user".<|eot|><|start|>user<|message|>Hi<|eot|><|start|>assistant'},
     {'name': 'ns tools name_only',
      'messages': [{'role': 'user', 'content': 'Hi'}],
      'tools': [{'type': 'namespace',
                 'name': 'fs',
                 'description': 'File operations.',
                 'tools': [{'type': 'function',
                            'function': {'name': 'ls', 'description': 'List dir', 'parameters': {}}},
                           {'type': 'function',
                            'function': {'name': 'rm', 'description': 'Remove', 'defer_loading': True}}]},
                {'type': 'namespace',
                 'name': 'git',
                 'description': 'Git tools.',
                 'defer_loading': True,
                 'tools': [{'type': 'function',
                            'function': {'name': 'status', 'description': 'Status', 'defer_loading': False}},
                           {'type': 'function', 'function': {'name': 'push', 'description': 'Push'}}]},
                {'type': 'function',
                 'function': {'name': 'add',
                              'description': 'Add two numbers.',
                              'parameters': {'type': 'object',
                                             'properties': {'b': {'type': 'integer', 'description': 'second'},
                                                            'a': {'type': 'integer'}},
                                             'required': ['a', 'b']}}}],
      'deferred_render_mode': 'tool_name_only',
      'text': '<|begin_of_text|><|start|>system<|message|>You are an open source large language model trained by '
              'Meta Superintelligence Labs\n'
              '\n'
              'Knowledge cutoff: 2026-02-28.\n'
              '\n'
              "In this environment you have access to a set of tools you can use to answer the user's question.\n"
              '\n'
              'You can invoke a function by writing a "<atem:function_calls>" block like the following:\n'
              '<atem:function_calls>\n'
              '<atem:invoke name="$FUNCTION_NAME">\n'
              '<atem:parameter name="$PARAMETER_NAME">$PARAMETER_VALUE</atem:parameter>\n'
              '...\n'
              '</atem:invoke>\n'
              '</atem:function_calls>\n'
              '\n'
              'String and scalar parameters should be specified as is, while lists and objects should use JSON '
              'format. Note that spaces for string values are not stripped. The output is not expected to be valid '
              'XML and is parsed with regular expressions.\n'
              'Here are the functions available in JSONSchema format:\n'
              '// Tool metadata\n'
              '{"name": "fs", "description": "File operations."}\n'
              '{"name": "git", "description": "[deferred: use tool_search to load descriptions and schemas]", '
              '"has_deferred_functions": true}\n'
              '{"name": "", "description": ""}\n'
              '// Function schemas\n'
              '{"name": "fs.ls", "description": "List dir", "parameters": {"type": "object", "properties": {}, '
              '"additionalProperties": false}}\n'
              '{"name": "fs.rm", "description": "[deferred: use tool_search to load full schema]", '
              '"defer_loading": true}\n'
              '{"name": "git.status", "description": "Status", "parameters": {"type": "object", "properties": {}, '
              '"additionalProperties": false}}\n'
              '{"name": "git.push", "description": "[deferred: use tool_search to load full schema]", '
              '"defer_loading": true}\n'
              '{"name": "add", "description": "Add two numbers.", "parameters": {"type": "object", "properties": '
              '{"b": {"type": "integer", "description": "second"}, "a": {"type": "integer"}}, "required": ["a", '
              '"b"], "additionalProperties": false}}\n'
              '\n'
              'Here are examples of how to call functions in the tool set. To make parallel tool calls, emit each '
              'call as its own message (one tool call per message) in consecutive messages, as shown below:\n'
              '(If the tool namespace is not specified, invoke the function directly as `example_function_name_1` '
              'rather than `example_tool_name_1.example_function_name_1`)\n'
              '\n'
              'to=example_tool_name_1.example_function_name_1\n'
              '\n'
              '<atem:function_calls>\n'
              '<atem:invoke name="example_tool_name_1.example_function_name_1">\n'
              '<atem:parameter name="example_parameter_1">value_1</atem:parameter>\n'
              '</atem:invoke>\n'
              '</atem:function_calls>\n'
              '\n'
              'to=example_tool_name_2.example_function_name_2\n'
              '\n'
              '<atem:function_calls>\n'
              '<atem:invoke name="example_tool_name_2.example_function_name_2">\n'
              '<atem:parameter name="example_parameter_2">This is the value for the second parameter\n'
              'that can span\n'
              '"multiple" lines\n'
              '</atem:parameter>\n'
              '<atem:parameter name="example_parameter_3">value_3</atem:parameter>\n'
              '</atem:invoke>\n'
              '</atem:function_calls>\n'
              '\n'
              'Tool Use Constraints:\n'
              'You can only invoke one tool call in a single message. To invoke multiple tools in parallel, emit '
              'them across separate messages in the same assistant turn, one per message.\n'
              '\n'
              'Reasoning strength: 512.\n'
              '\n'
              'Use the appropriate recipient for each message:\n'
              '\n'
              '- "self": private reasoning and tool planning.\n'
              '- "commentary": user-visible intermediate updates while the assistant will continue working, '
              'including messages sent to the user before or between tool calls.\n'
              '- "tool" or "[tool name]": the name of the tool to call.\n'
              '- "user": messages that end the assistant turn, such as a completed response or clarification '
              "question that waits for the user's reply; do not use for pre-tool updates or partial responses.\n"
              '\n'
              '# Valid recipients: "self", "commentary", "[func_name] (e.g., add)", "fs.*", "git.*", '
              '"user".<|eot|><|start|>user<|message|>Hi<|eot|><|start|>assistant'},
     {'name': 'call + result',
      'messages': [{'role': 'user', 'content': 'Hi'},
                   {'role': 'assistant',
                    'content': '',
                    'tool_calls': [{'id': 'c1',
                                    'type': 'function',
                                    'function': {'name': 'add', 'arguments': {'b': 2, 'a': 1}}}]},
                   {'role': 'tool', 'content': '3', 'tool_call_id': 'c1'}],
      'tools': [{'type': 'function',
                 'function': {'name': 'add',
                              'description': 'Add two numbers.',
                              'parameters': {'type': 'object',
                                             'properties': {'b': {'type': 'integer', 'description': 'second'},
                                                            'a': {'type': 'integer'}},
                                             'required': ['a', 'b']}}}],
      'text': '<|begin_of_text|><|start|>system<|message|>You are an open source large language model trained by '
              'Meta Superintelligence Labs\n'
              '\n'
              'Knowledge cutoff: 2026-02-28.\n'
              '\n'
              "In this environment you have access to a set of tools you can use to answer the user's question.\n"
              '\n'
              'You can invoke a function by writing a "<atem:function_calls>" block like the following:\n'
              '<atem:function_calls>\n'
              '<atem:invoke name="$FUNCTION_NAME">\n'
              '<atem:parameter name="$PARAMETER_NAME">$PARAMETER_VALUE</atem:parameter>\n'
              '...\n'
              '</atem:invoke>\n'
              '</atem:function_calls>\n'
              '\n'
              'String and scalar parameters should be specified as is, while lists and objects should use JSON '
              'format. Note that spaces for string values are not stripped. The output is not expected to be valid '
              'XML and is parsed with regular expressions.\n'
              'Here are the functions available in JSONSchema format:\n'
              '// Tool metadata\n'
              '{"name": "", "description": ""}\n'
              '// Function schemas\n'
              '{"name": "add", "description": "Add two numbers.", "parameters": {"type": "object", "properties": '
              '{"b": {"type": "integer", "description": "second"}, "a": {"type": "integer"}}, "required": ["a", '
              '"b"], "additionalProperties": false}}\n'
              '\n'
              'Here are examples of how to call functions in the tool set. To make parallel tool calls, emit each '
              'call as its own message (one tool call per message) in consecutive messages, as shown below:\n'
              '(If the tool namespace is not specified, invoke the function directly as `example_function_name_1` '
              'rather than `example_tool_name_1.example_function_name_1`)\n'
              '\n'
              'to=example_tool_name_1.example_function_name_1\n'
              '\n'
              '<atem:function_calls>\n'
              '<atem:invoke name="example_tool_name_1.example_function_name_1">\n'
              '<atem:parameter name="example_parameter_1">value_1</atem:parameter>\n'
              '</atem:invoke>\n'
              '</atem:function_calls>\n'
              '\n'
              'to=example_tool_name_2.example_function_name_2\n'
              '\n'
              '<atem:function_calls>\n'
              '<atem:invoke name="example_tool_name_2.example_function_name_2">\n'
              '<atem:parameter name="example_parameter_2">This is the value for the second parameter\n'
              'that can span\n'
              '"multiple" lines\n'
              '</atem:parameter>\n'
              '<atem:parameter name="example_parameter_3">value_3</atem:parameter>\n'
              '</atem:invoke>\n'
              '</atem:function_calls>\n'
              '\n'
              'Tool Use Constraints:\n'
              'You can only invoke one tool call in a single message. To invoke multiple tools in parallel, emit '
              'them across separate messages in the same assistant turn, one per message.\n'
              '\n'
              'Reasoning strength: 512.\n'
              '\n'
              'Use the appropriate recipient for each message:\n'
              '\n'
              '- "self": private reasoning and tool planning.\n'
              '- "commentary": user-visible intermediate updates while the assistant will continue working, '
              'including messages sent to the user before or between tool calls.\n'
              '- "tool" or "[tool name]": the name of the tool to call.\n'
              '- "user": messages that end the assistant turn, such as a completed response or clarification '
              "question that waits for the user's reply; do not use for pre-tool updates or partial responses.\n"
              '\n'
              '# Valid recipients: "self", "commentary", "[func_name] (e.g., add)", '
              '"user".<|eot|><|start|>user<|message|>Hi<|eot|><|start|>assistant '
              'to=add<|message|><atem:function_calls>\n'
              '<atem:invoke name="add">\n'
              '<atem:parameter name="b">2</atem:parameter>\n'
              '<atem:parameter name="a">1</atem:parameter>\n'
              '</atem:invoke>\n'
              '</atem:function_calls><|eot|><|start|>tool add<|message|><tool_output name="add">\n'
              '3\n'
              '</tool_output><|eot|><|start|>assistant'},
     {'name': 'call + content + reasoning',
      'messages': [{'role': 'user', 'content': 'Hi'},
                   {'role': 'assistant',
                    'tool_calls': [{'id': 'c1',
                                    'type': 'function',
                                    'function': {'name': 'add', 'arguments': {'a': 1, 'b': 2}}}],
                    'content': 'Let me add.',
                    'reasoning_content': 'Need add.'},
                   {'role': 'tool', 'content': '3', 'name': 'add'}, {'role': 'assistant', 'content': 'It is 3.'}],
      'tools': [{'type': 'function',
                 'function': {'name': 'add',
                              'description': 'Add two numbers.',
                              'parameters': {'type': 'object',
                                             'properties': {'b': {'type': 'integer', 'description': 'second'},
                                                            'a': {'type': 'integer'}},
                                             'required': ['a', 'b']}}}],
      'text': '<|begin_of_text|><|start|>system<|message|>You are an open source large language model trained by '
              'Meta Superintelligence Labs\n'
              '\n'
              'Knowledge cutoff: 2026-02-28.\n'
              '\n'
              "In this environment you have access to a set of tools you can use to answer the user's question.\n"
              '\n'
              'You can invoke a function by writing a "<atem:function_calls>" block like the following:\n'
              '<atem:function_calls>\n'
              '<atem:invoke name="$FUNCTION_NAME">\n'
              '<atem:parameter name="$PARAMETER_NAME">$PARAMETER_VALUE</atem:parameter>\n'
              '...\n'
              '</atem:invoke>\n'
              '</atem:function_calls>\n'
              '\n'
              'String and scalar parameters should be specified as is, while lists and objects should use JSON '
              'format. Note that spaces for string values are not stripped. The output is not expected to be valid '
              'XML and is parsed with regular expressions.\n'
              'Here are the functions available in JSONSchema format:\n'
              '// Tool metadata\n'
              '{"name": "", "description": ""}\n'
              '// Function schemas\n'
              '{"name": "add", "description": "Add two numbers.", "parameters": {"type": "object", "properties": '
              '{"b": {"type": "integer", "description": "second"}, "a": {"type": "integer"}}, "required": ["a", '
              '"b"], "additionalProperties": false}}\n'
              '\n'
              'Here are examples of how to call functions in the tool set. To make parallel tool calls, emit each '
              'call as its own message (one tool call per message) in consecutive messages, as shown below:\n'
              '(If the tool namespace is not specified, invoke the function directly as `example_function_name_1` '
              'rather than `example_tool_name_1.example_function_name_1`)\n'
              '\n'
              'to=example_tool_name_1.example_function_name_1\n'
              '\n'
              '<atem:function_calls>\n'
              '<atem:invoke name="example_tool_name_1.example_function_name_1">\n'
              '<atem:parameter name="example_parameter_1">value_1</atem:parameter>\n'
              '</atem:invoke>\n'
              '</atem:function_calls>\n'
              '\n'
              'to=example_tool_name_2.example_function_name_2\n'
              '\n'
              '<atem:function_calls>\n'
              '<atem:invoke name="example_tool_name_2.example_function_name_2">\n'
              '<atem:parameter name="example_parameter_2">This is the value for the second parameter\n'
              'that can span\n'
              '"multiple" lines\n'
              '</atem:parameter>\n'
              '<atem:parameter name="example_parameter_3">value_3</atem:parameter>\n'
              '</atem:invoke>\n'
              '</atem:function_calls>\n'
              '\n'
              'Tool Use Constraints:\n'
              'You can only invoke one tool call in a single message. To invoke multiple tools in parallel, emit '
              'them across separate messages in the same assistant turn, one per message.\n'
              '\n'
              'Reasoning strength: 512.\n'
              '\n'
              'Use the appropriate recipient for each message:\n'
              '\n'
              '- "self": private reasoning and tool planning.\n'
              '- "commentary": user-visible intermediate updates while the assistant will continue working, '
              'including messages sent to the user before or between tool calls.\n'
              '- "tool" or "[tool name]": the name of the tool to call.\n'
              '- "user": messages that end the assistant turn, such as a completed response or clarification '
              "question that waits for the user's reply; do not use for pre-tool updates or partial responses.\n"
              '\n'
              '# Valid recipients: "self", "commentary", "[func_name] (e.g., add)", '
              '"user".<|eot|><|start|>user<|message|>Hi<|eot|><|start|>assistant to=self<|message|>Need '
              'add.<|eom|><|start|>assistant to=commentary<|message|>Let me add.<|eom|><|start|>assistant '
              'to=add<|message|><atem:function_calls>\n'
              '<atem:invoke name="add">\n'
              '<atem:parameter name="a">1</atem:parameter>\n'
              '<atem:parameter name="b">2</atem:parameter>\n'
              '</atem:invoke>\n'
              '</atem:function_calls><|eot|><|start|>tool add<|message|><tool_output name="add">\n'
              '3\n'
              '</tool_output><|eot|><|start|>assistant to=user<|message|>It is 3.<|eot|><|start|>assistant'},
     {'name': 'two calls + consecutive asst',
      'messages': [{'role': 'user', 'content': 'Hi'},
                   {'role': 'assistant',
                    'tool_calls': [{'id': 'a',
                                    'type': 'function',
                                    'function': {'name': 'f', 'arguments': {'x': 1}}},
                                   {'id': 'b',
                                    'type': 'function',
                                    'function': {'name': 'g', 'arguments': {'y': 2}}}],
                    'content': 'C',
                    'reasoning_content': 'R'},
                   {'role': 'assistant', 'content': 'Hello.'},
                   {'role': 'tool', 'content': 'B', 'tool_call_id': 'b'},
                   {'role': 'tool', 'content': 'A', 'tool_call_id': 'a'}],
      'text': '<|begin_of_text|><|start|>system<|message|>You are an open source large language model trained by '
              'Meta Superintelligence Labs\n'
              '\n'
              'Knowledge cutoff: 2026-02-28.\n'
              '\n'
              'Reasoning strength: 512.\n'
              '\n'
              'Use the appropriate recipient for each message:\n'
              '\n'
              '- "self": private reasoning and tool planning.\n'
              '- "commentary": user-visible intermediate updates while the assistant will continue working, '
              'including messages sent to the user before or between tool calls.\n'
              '- "user": messages that end the assistant turn, such as a completed response or clarification '
              "question that waits for the user's reply; do not use for pre-tool updates or partial responses.\n"
              '\n'
              '# Valid recipients: "self", "commentary", '
              '"user".<|eot|><|start|>user<|message|>Hi<|eot|><|start|>assistant '
              'to=self<|message|>R<|eom|><|start|>assistant to=commentary<|message|>C<|eom|><|start|>assistant '
              'to=f<|message|><atem:function_calls>\n'
              '<atem:invoke name="f">\n'
              '<atem:parameter name="x">1</atem:parameter>\n'
              '</atem:invoke>\n'
              '</atem:function_calls><|eom|><|start|>assistant to=g<|message|><atem:function_calls>\n'
              '<atem:invoke name="g">\n'
              '<atem:parameter name="y">2</atem:parameter>\n'
              '</atem:invoke>\n'
              '</atem:function_calls><|eom|><|start|>assistant to=user<|message|>Hello.<|eot|><|start|>tool '
              'g<|message|><tool_output name="g">\n'
              'B\n'
              '</tool_output><|eot|><|start|>tool f<|message|><tool_output name="f">\n'
              'A\n'
              '</tool_output><|eot|><|start|>assistant'},
     {'name': 'args types',
      'messages': [{'role': 'user', 'content': 'Hi'},
                   {'role': 'assistant',
                    'content': '',
                    'tool_calls': [{'id': 'c1',
                                    'type': 'function',
                                    'function': {'name': 'add',
                                                 'arguments': {'s': "<a href='x'>&amp;</a> <|eot|>\nline2",
                                                               't': True,
                                                               'f': False,
                                                               'n': None,
                                                               'i': 42,
                                                               'd': {'b': 1, 'a': [2, 'na\xefve']},
                                                               'l': [1, 'two', False]}}}]}],
      'text': '<|begin_of_text|><|start|>system<|message|>You are an open source large language model trained by '
              'Meta Superintelligence Labs\n'
              '\n'
              'Knowledge cutoff: 2026-02-28.\n'
              '\n'
              'Reasoning strength: 512.\n'
              '\n'
              'Use the appropriate recipient for each message:\n'
              '\n'
              '- "self": private reasoning and tool planning.\n'
              '- "commentary": user-visible intermediate updates while the assistant will continue working, '
              'including messages sent to the user before or between tool calls.\n'
              '- "user": messages that end the assistant turn, such as a completed response or clarification '
              "question that waits for the user's reply; do not use for pre-tool updates or partial responses.\n"
              '\n'
              '# Valid recipients: "self", "commentary", '
              '"user".<|eot|><|start|>user<|message|>Hi<|eot|><|start|>assistant '
              'to=add<|message|><atem:function_calls>\n'
              '<atem:invoke name="add">\n'
              '<atem:parameter name="s"><a href=\'x\'>&amp;</a> < |eot|>\n'
              'line2</atem:parameter>\n'
              '<atem:parameter name="t">true</atem:parameter>\n'
              '<atem:parameter name="f">false</atem:parameter>\n'
              '<atem:parameter name="n">null</atem:parameter>\n'
              '<atem:parameter name="i">42</atem:parameter>\n'
              '<atem:parameter name="d">{"b": 1, "a": [2, "na\xefve"]}</atem:parameter>\n'
              '<atem:parameter name="l">[1, "two", false]</atem:parameter>\n'
              '</atem:invoke>\n'
              '</atem:function_calls><|eot|><|start|>assistant'},
     {'name': 'args empty',
      'messages': [{'role': 'user', 'content': 'Hi'},
                   {'role': 'assistant',
                    'content': '',
                    'tool_calls': [{'id': 'c1',
                                    'type': 'function',
                                    'function': {'name': 'add', 'arguments': {}}}]}],
      'text': '<|begin_of_text|><|start|>system<|message|>You are an open source large language model trained by '
              'Meta Superintelligence Labs\n'
              '\n'
              'Knowledge cutoff: 2026-02-28.\n'
              '\n'
              'Reasoning strength: 512.\n'
              '\n'
              'Use the appropriate recipient for each message:\n'
              '\n'
              '- "self": private reasoning and tool planning.\n'
              '- "commentary": user-visible intermediate updates while the assistant will continue working, '
              'including messages sent to the user before or between tool calls.\n'
              '- "user": messages that end the assistant turn, such as a completed response or clarification '
              "question that waits for the user's reply; do not use for pre-tool updates or partial responses.\n"
              '\n'
              '# Valid recipients: "self", "commentary", '
              '"user".<|eot|><|start|>user<|message|>Hi<|eot|><|start|>assistant '
              'to=add<|message|><atem:function_calls>\n'
              '<atem:invoke name="add">\n'
              '</atem:invoke>\n'
              '</atem:function_calls><|eot|><|start|>assistant'},
     {'name': 'tool unknown id',
      'messages': [{'role': 'user', 'content': 'Hi'},
                   {'role': 'assistant',
                    'content': '',
                    'tool_calls': [{'id': 'c1',
                                    'type': 'function',
                                    'function': {'name': 'add', 'arguments': {'x': 1}}}]},
                   {'role': 'tool', 'content': 'A', 'tool_call_id': 'zzz'}],
      'text': '<|begin_of_text|><|start|>system<|message|>You are an open source large language model trained by '
              'Meta Superintelligence Labs\n'
              '\n'
              'Knowledge cutoff: 2026-02-28.\n'
              '\n'
              'Reasoning strength: 512.\n'
              '\n'
              'Use the appropriate recipient for each message:\n'
              '\n'
              '- "self": private reasoning and tool planning.\n'
              '- "commentary": user-visible intermediate updates while the assistant will continue working, '
              'including messages sent to the user before or between tool calls.\n'
              '- "user": messages that end the assistant turn, such as a completed response or clarification '
              "question that waits for the user's reply; do not use for pre-tool updates or partial responses.\n"
              '\n'
              '# Valid recipients: "self", "commentary", '
              '"user".<|eot|><|start|>user<|message|>Hi<|eot|><|start|>assistant '
              'to=add<|message|><atem:function_calls>\n'
              '<atem:invoke name="add">\n'
              '<atem:parameter name="x">1</atem:parameter>\n'
              '</atem:invoke>\n'
              '</atem:function_calls><|eot|><|start|>tool zzz<|message|><tool_output name="zzz">\n'
              'A\n'
              '</tool_output><|eot|><|start|>assistant'},
     {'name': 'tool name wins',
      'messages': [{'role': 'user', 'content': 'Hi'},
                   {'role': 'assistant',
                    'content': '',
                    'tool_calls': [{'id': 'c1',
                                    'type': 'function',
                                    'function': {'name': 'add', 'arguments': {'x': 1}}}]},
                   {'role': 'tool', 'content': 'A', 'tool_call_id': 'c1', 'name': 'other'}],
      'text': '<|begin_of_text|><|start|>system<|message|>You are an open source large language model trained by '
              'Meta Superintelligence Labs\n'
              '\n'
              'Knowledge cutoff: 2026-02-28.\n'
              '\n'
              'Reasoning strength: 512.\n'
              '\n'
              'Use the appropriate recipient for each message:\n'
              '\n'
              '- "self": private reasoning and tool planning.\n'
              '- "commentary": user-visible intermediate updates while the assistant will continue working, '
              'including messages sent to the user before or between tool calls.\n'
              '- "user": messages that end the assistant turn, such as a completed response or clarification '
              "question that waits for the user's reply; do not use for pre-tool updates or partial responses.\n"
              '\n'
              '# Valid recipients: "self", "commentary", '
              '"user".<|eot|><|start|>user<|message|>Hi<|eot|><|start|>assistant '
              'to=add<|message|><atem:function_calls>\n'
              '<atem:invoke name="add">\n'
              '<atem:parameter name="x">1</atem:parameter>\n'
              '</atem:invoke>\n'
              '</atem:function_calls><|eot|><|start|>tool other<|message|><tool_output name="other">\n'
              'A\n'
              '</tool_output><|eot|><|start|>assistant'},
     {'name': 'tool parts',
      'messages': [{'role': 'user', 'content': 'Hi'},
                   {'role': 'assistant',
                    'content': '',
                    'tool_calls': [{'id': 'c1',
                                    'type': 'function',
                                    'function': {'name': 'add', 'arguments': {'x': 1}}}]},
                   {'role': 'tool',
                    'content': [{'type': 'text', 'text': 'P1'}, {'type': 'text', 'text': 'P2'}],
                    'tool_call_id': 'c1'}],
      'text': '<|begin_of_text|><|start|>system<|message|>You are an open source large language model trained by '
              'Meta Superintelligence Labs\n'
              '\n'
              'Knowledge cutoff: 2026-02-28.\n'
              '\n'
              'Reasoning strength: 512.\n'
              '\n'
              'Use the appropriate recipient for each message:\n'
              '\n'
              '- "self": private reasoning and tool planning.\n'
              '- "commentary": user-visible intermediate updates while the assistant will continue working, '
              'including messages sent to the user before or between tool calls.\n'
              '- "user": messages that end the assistant turn, such as a completed response or clarification '
              "question that waits for the user's reply; do not use for pre-tool updates or partial responses.\n"
              '\n'
              '# Valid recipients: "self", "commentary", '
              '"user".<|eot|><|start|>user<|message|>Hi<|eot|><|start|>assistant '
              'to=add<|message|><atem:function_calls>\n'
              '<atem:invoke name="add">\n'
              '<atem:parameter name="x">1</atem:parameter>\n'
              '</atem:invoke>\n'
              '</atem:function_calls><|eot|><|start|>tool add<|message|><tool_output name="add">\n'
              'P1P2\n'
              '</tool_output><|eot|><|start|>assistant'},
     {'name': 'json_schema',
      'messages': [{'role': 'user', 'content': 'Hi'}],
      'response_format': {'type': 'json_schema',
                          'json_schema': {'name': 'ans',
                                          'schema': {'type': 'object', 'properties': {'x': {'type': 'integer'}}}}},
      'text': '<|begin_of_text|><|start|>system<|message|>You are an open source large language model trained by '
              'Meta Superintelligence Labs\n'
              '\n'
              'Knowledge cutoff: 2026-02-28.\n'
              '\n'
              "In your final response to the user's latest message the output must adhere to the following json "
              'schema: {"type": "object", "properties": {"x": {"type": "integer"}}}\n'
              '\n'
              'Reasoning strength: 512.\n'
              '\n'
              'Use the appropriate recipient for each message:\n'
              '\n'
              '- "self": private reasoning and tool planning.\n'
              '- "commentary": user-visible intermediate updates while the assistant will continue working, '
              'including messages sent to the user before or between tool calls.\n'
              '- "user": messages that end the assistant turn, such as a completed response or clarification '
              "question that waits for the user's reply; do not use for pre-tool updates or partial responses.\n"
              '\n'
              '# Valid recipients: "self", "commentary", '
              '"user".<|eot|><|start|>user<|message|>Hi<|eot|><|start|>assistant'},
     {'name': 'current_date',
      'messages': [{'role': 'user', 'content': 'Hi'}],
      'current_date': '2026-03-15',
      'cutoff_date': '2026-02-28',
      'text': '<|begin_of_text|><|start|>system<|message|>You are an open source large language model trained by '
              'Meta Superintelligence Labs\n'
              '\n'
              'Knowledge cutoff: 2026-02-28.\n'
              '\n'
              'Current date: 2026-03-15.\n'
              '\n'
              'Reasoning strength: 512.\n'
              '\n'
              'Use the appropriate recipient for each message:\n'
              '\n'
              '- "self": private reasoning and tool planning.\n'
              '- "commentary": user-visible intermediate updates while the assistant will continue working, '
              'including messages sent to the user before or between tool calls.\n'
              '- "user": messages that end the assistant turn, such as a completed response or clarification '
              "question that waits for the user's reply; do not use for pre-tool updates or partial responses.\n"
              '\n'
              '# Valid recipients: "self", "commentary", '
              '"user".<|eot|><|start|>user<|message|>Hi<|eot|><|start|>assistant'},
     {'name': "effort 'low'",
      'messages': [{'role': 'user', 'content': 'Hi'}],
      'reasoning_effort': 'low',
      'text': '<|begin_of_text|><|start|>system<|message|>You are an open source large language model trained by '
              'Meta Superintelligence Labs\n'
              '\n'
              'Knowledge cutoff: 2026-02-28.\n'
              '\n'
              'Reasoning strength: 8.\n'
              '\n'
              'Use the appropriate recipient for each message:\n'
              '\n'
              '- "self": private reasoning and tool planning.\n'
              '- "commentary": user-visible intermediate updates while the assistant will continue working, '
              'including messages sent to the user before or between tool calls.\n'
              '- "user": messages that end the assistant turn, such as a completed response or clarification '
              "question that waits for the user's reply; do not use for pre-tool updates or partial responses.\n"
              '\n'
              '# Valid recipients: "self", "commentary", '
              '"user".<|eot|><|start|>user<|message|>Hi<|eot|><|start|>assistant'},
     {'name': "effort 'medium'",
      'messages': [{'role': 'user', 'content': 'Hi'}],
      'reasoning_effort': 'medium',
      'text': '<|begin_of_text|><|start|>system<|message|>You are an open source large language model trained by '
              'Meta Superintelligence Labs\n'
              '\n'
              'Knowledge cutoff: 2026-02-28.\n'
              '\n'
              'Reasoning strength: 32.\n'
              '\n'
              'Use the appropriate recipient for each message:\n'
              '\n'
              '- "self": private reasoning and tool planning.\n'
              '- "commentary": user-visible intermediate updates while the assistant will continue working, '
              'including messages sent to the user before or between tool calls.\n'
              '- "user": messages that end the assistant turn, such as a completed response or clarification '
              "question that waits for the user's reply; do not use for pre-tool updates or partial responses.\n"
              '\n'
              '# Valid recipients: "self", "commentary", '
              '"user".<|eot|><|start|>user<|message|>Hi<|eot|><|start|>assistant'},
     {'name': "effort 'high'",
      'messages': [{'role': 'user', 'content': 'Hi'}],
      'reasoning_effort': 'high',
      'text': '<|begin_of_text|><|start|>system<|message|>You are an open source large language model trained by '
              'Meta Superintelligence Labs\n'
              '\n'
              'Knowledge cutoff: 2026-02-28.\n'
              '\n'
              'Reasoning strength: 256.\n'
              '\n'
              'Use the appropriate recipient for each message:\n'
              '\n'
              '- "self": private reasoning and tool planning.\n'
              '- "commentary": user-visible intermediate updates while the assistant will continue working, '
              'including messages sent to the user before or between tool calls.\n'
              '- "user": messages that end the assistant turn, such as a completed response or clarification '
              "question that waits for the user's reply; do not use for pre-tool updates or partial responses.\n"
              '\n'
              '# Valid recipients: "self", "commentary", '
              '"user".<|eot|><|start|>user<|message|>Hi<|eot|><|start|>assistant'},
     {'name': "effort 'xhigh'",
      'messages': [{'role': 'user', 'content': 'Hi'}],
      'reasoning_effort': 'xhigh',
      'text': '<|begin_of_text|><|start|>system<|message|>You are an open source large language model trained by '
              'Meta Superintelligence Labs\n'
              '\n'
              'Knowledge cutoff: 2026-02-28.\n'
              '\n'
              'Reasoning strength: 512.\n'
              '\n'
              'Use the appropriate recipient for each message:\n'
              '\n'
              '- "self": private reasoning and tool planning.\n'
              '- "commentary": user-visible intermediate updates while the assistant will continue working, '
              'including messages sent to the user before or between tool calls.\n'
              '- "user": messages that end the assistant turn, such as a completed response or clarification '
              "question that waits for the user's reply; do not use for pre-tool updates or partial responses.\n"
              '\n'
              '# Valid recipients: "self", "commentary", '
              '"user".<|eot|><|start|>user<|message|>Hi<|eot|><|start|>assistant'}]
)
