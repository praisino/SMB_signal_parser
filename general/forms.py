from flask_wtf import FlaskForm
from wtforms import StringField, FloatField, IntegerField, BooleanField, SubmitField
from wtforms.validators import DataRequired, NumberRange, Optional
from .signal_parser import parse_signal_with_llm

class SignalForm(FlaskForm):
    signal = StringField('Signal', validators=[DataRequired()])
    default_lot_size = FloatField('Default Lot Size', default=0.01, validators=[NumberRange(min=0.01)])
    number_of_trades = IntegerField('Number of Trades', default=1, validators=[NumberRange(min=1)])
    enable_break_even = BooleanField('Enable Break Even')
    submit = SubmitField('Submit')

    def parse_signal(self):
        parsed_data = parse_signal_with_llm(self.signal.data)
        return parsed_data
