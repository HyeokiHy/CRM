package com.example.b2bcrm.deal.dto;

import jakarta.validation.constraints.NotBlank;

public class DealMoveRequest {

    @NotBlank
    private String direction;

    public String getDirection() {
        return direction;
    }

    public void setDirection(String direction) {
        this.direction = direction;
    }
}
