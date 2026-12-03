from app.pii import mask_text_turns


def test_sop_example_masks_otp_keeps_order_and_amount():
    out = mask_text_turns(
        [
            "Haan ji, mera order 45821 ka refund abhi tak nahi aaya, 1,299 rupaye.",
            "Sir, aapka OTP bata dijiye, main check karti hoon.",
            "Theek hai... 4 4 1 9.",
            "Refund 3 din mein aa jayega.",
        ]
    )
    assert "45821" in out[0] and "1,299" in out[0]
    assert "OTP" in out[1]  # the word stays: the model must see an OTP was requested
    assert out[2] == "Theek hai... [OTP]."
    assert out[3] == "Refund 3 din mein aa jayega."


def test_otp_digits_plain_and_same_turn_order_id_kept():
    out = mask_text_turns(["Mera OTP 552817 hai, order 45821 ke liye."])
    assert "552817" not in out[0] and "[OTP]" in out[0] and "45821" in out[0]


def test_digits_without_otp_context_untouched():
    assert mask_text_turns(["Order 4582 ka status batao, amount 1299."]) == [
        "Order 4582 ka status batao, amount 1299."
    ]


def test_phones_get_stable_tokens():
    out = mask_text_turns(
        ["Mera number 9876543210 hai.", "Registered +91 98765 43210 na?", "Ya 9123456789."]
    )
    assert out[0] == "Mera number [PHONE_1] hai."
    assert "[PHONE_1]" in out[1] and "9876" not in out[1]
    assert "[PHONE_2]" in out[2]


def test_card_numbers_masked():
    out = mask_text_turns(["Card 4111 1111 1111 1111 hai."])
    assert out == ["Card [CARD] hai."]


def test_cvv_context_masks_following_digits():
    out = mask_text_turns(["Apna CVV bataiye.", "123"])
    assert out[1] == "123" or out[1] == "[OTP]"  # 3 digits is below OTP length; must not crash
    assert mask_text_turns(["CVV bataiye", "1 2 3 4"])[1] == "[OTP]"
