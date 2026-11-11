from io_layer.output_display import OutputDisplay


 
 
class InputHandler:
    BACK_COMMAND = "back"
    QUIT_COMMANDS = ('q',"quit", "exit")
    QUIT_VALUE = "Quit"
    LOAD_VALUE = "Load Recommendation"
 
    def __init__(self, output: OutputDisplay, questions, reader=input):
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
            
            if answer == "back":
                idx -= 1
                continue
            if answer == "quit":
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

    def _show_question(self, question, idx, total):
        out = self._output          # all colours/layout are delegated to it
 
        out.print_question_header(idx + 1, total)
 
        # Question prompt
        print()
        print(out.paint(f"  {question.prompt}", "bold"))
 
        # Multiple-choice options
        if question.choices:
            print()
            out.print_choices(question.choices, compact=question.compact)
 
        # Hint about going back (not shown on the first question)
        if idx > 0:
            print()
            print(out.paint(
                "  (type 'back' to return to the previous question, or 'quit' to exit)",
                "dim",
            ))
 
        print()
 
    def _read_valid_answer(self, question, can_go_back):
        """Keep asking until the answer is valid, or the user goes back / quits.
        Only the input line repeats on a bad answer, not the whole question."""
        while True:
            raw = self._read_line()
            command = raw.strip().lower()
 
            # Handle 'back' BEFORE validation so it never reaches validate_input
            if command == self.BACK_COMMAND:
                if not can_go_back:
                    self._output.print_input_error("You're already at the first question.")
                    continue
                return 'back'
 
            if command in self.QUIT_COMMANDS:
                return 'quit'
 
            try:
                return self.validate_input(raw, question)
            except ValueError as e:
                self._output.print_input_error(str(e))
 
            # ctrl c is intentionally not caught here so main.py's goodbye
            # message is used
 
    def _read_line(self):
        """Print the styled input cursor and read one line."""
        return self._reader("  " + self._output.paint(">", "bold", "cyan") + " ")


    def recommendation_menu(self,results):
        # outer loop: show the list again after the user leaves a details page
        while True:
            self._output.display(results)

            while True:
                # strip/lower so "Q", "Back" and "back " also work
                choice = self._read_line().strip().lower()

                if choice in ("q", "quit", "exit"):
                    return

                elif choice=="back":
                    return "restart"

                try:
                    number = int(choice)
                except ValueError:
                    self._output.print_input_error(
                        f"Please enter a number from 1 to {len(results)}, Q, or 'back'."
                    )
                    continue

                if not 1 <= number <= len(results):
                    self._output.print_input_error(
                        f"Please enter a number from 1 to {len(results)}, or Q, or 'back'."
                    )
                    continue

                # Show detailed breakdown for selected car
                self._output.display_recommendation_details(results[number - 1])

                print()
                print(self._output.paint("-" * self._output.WIDTH, "dim"))
                input(
                    "  Press Enter to return to the recommendation list..."
                )
                break   # leave the input loop -> outer loop redraws the list



if __name__ == "__main__":
    import schemas
    import data_manager as data
    from questions import QuestionFactory
 
    listings = data.load_listings()
    factory = QuestionFactory(
        valid_brands=data.get_unique_brands(listings),
        car_types=schemas.CAR_TYPES,
    )
    questions = factory.build_all(schemas.USER_INPUT_SCHEMA)
    print(InputHandler(OutputDisplay(), questions).collect_input())