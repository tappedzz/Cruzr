

_BACK = object()   # sentinel: the user typed 'back'
_QUIT = object()   # sentinel: the user typed 'quit' / 'exit'
 
 
class InputHandler:
    BACK_COMMAND = "back"
    QUIT_COMMANDS = ("quit", "exit")
    QUIT_VALUE = "Quit"
    LOAD_VALUE = "Load Recommendation"
 
    def __init__(self, output: PromptDisplay, questions, reader=input):
        # DIP: everything this class needs is injected, nothing is created here.
        self._output = output
        self._questions = list(questions)
        self._reader = reader       # injectable so the handler can be tested
 
    # -- public API --------------------------------------------------------
    def collect_input(self):
        """Ask every question in turn, re-prompt on bad input, and let the user
        type 'back' to return to the previous question.
        Returns a clean dict of {field_name: value}."""
        record = {}
        total = len(self._questions)
 
        self._output.print_section_header("CAR PREFERENCES")
 
        idx = 0
        while idx < total:
            question = self._questions[idx]
            self._show_question(question, idx, total)
 
            answer = self._read_valid_answer(question, can_go_back=idx > 0)
 
            # leave the input loop first, then step back a question
            if answer is _BACK:
                idx -= 1
                continue
            if answer is _QUIT:
                return {"new_or_load": self.QUIT_VALUE}
 
            record[question.field_name] = answer
 
            if answer == self.QUIT_VALUE:
                return record
 
            if answer == self.LOAD_VALUE:
                print()
                print(self._output.paint("  Loading previous recommendations...", "cyan"))
                return record
 
            idx += 1
 
        return record
 
    def validate_input(self, raw, question):
        """Validate one raw answer.
 
        OCP + LSP: no if/elif chain on question type. We just call
        question.validate(), and each Question subclass knows its own rules.
        Raises ValueError with a user-friendly message on bad input.
        """
        return question.validate(raw)