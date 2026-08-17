import re

from django.core.exceptions import ValidationError
from django.utils.translation import gettext as _


class MaxLengthValidator:
    """密码最大长度验证"""

    def __init__(self,max_length=64):
        self.max_length = max_length

    def validate(self,password,user = None):
        if len(password) > self.max_length:
            raise ValidationError(
                _('密码不能超过 %(max_length)d 位。'),
                code='password_too_long',
                params={'max_length': self.max_length},
            )

    def get_help_text(self):
        return _('密码不能超过 %(max_length)d 位。') % {'max_length': self.max_length}


class ComplexityValidator:
    """密码复杂度验证：必须包含大写字母、小写字母、数字"""

    def validate(self,password,user = None):
        errors = []

        if not re.search('[a-z]',password):
            errors.append('至少包含一个小写字母')

        if not re.search('[A-Z]',password):
            errors.append('至少包含一个大写字母')

        if not re.search('[0-9]',password):
            errors.append('至少包含一个数字')

        if errors:
            raise ValidationError(
                _('密码需包含大小写字母和数字。缺少：%(errors)s'),
                code='password_not_complex',
                params={'errors': '、'.join(errors)},
            )

    def get_help_text(self):
        return _('密码必须包含大写字母、小写字母和数字。')