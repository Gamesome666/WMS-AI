package com.wms.system.controller;

import com.baomidou.mybatisplus.core.conditions.query.LambdaQueryWrapper;
import com.baomidou.mybatisplus.core.toolkit.Wrappers;
import com.baomidou.mybatisplus.extension.plugins.pagination.Page;
import com.wms.common.PageQuery;
import com.wms.common.PageResult;
import com.wms.common.Result;
import com.wms.system.entity.LoginLog;
import com.wms.system.mapper.LoginLogMapper;
import com.wms.system.vo.LoginLogVO;
import lombok.RequiredArgsConstructor;
import org.springframework.util.StringUtils;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;

import java.util.ArrayList;
import java.util.List;

/** 登录日志 /api/system/loginlog。 */
@RestController
@RequestMapping("/api/system/loginlog")
@RequiredArgsConstructor
public class LoginLogController {

    private final LoginLogMapper loginLogMapper;

    @GetMapping("/page")
    public Result<PageResult<LoginLogVO>> page(PageQuery query,
                                               @RequestParam(value = "username", required = false) String username,
                                               @RequestParam(value = "status", required = false) Integer status) {
        Page<LoginLog> page = new Page<>(query.safePageNum(), query.safePageSize());
        LambdaQueryWrapper<LoginLog> wrapper = Wrappers.<LoginLog>lambdaQuery()
                .like(StringUtils.hasText(username), LoginLog::getUsername,
                        username == null ? null : username.trim())
                .eq(status != null, LoginLog::getStatus, status)
                .orderByDesc(LoginLog::getId);

        Page<LoginLog> result = loginLogMapper.selectPage(page, wrapper);
        List<LoginLogVO> list = new ArrayList<>();
        for (LoginLog row : result.getRecords()) {
            LoginLogVO vo = new LoginLogVO();
            vo.setId(row.getId());
            vo.setUsername(row.getUsername());
            vo.setIp(row.getIp());
            vo.setUserAgent(row.getUserAgent());
            vo.setStatus(row.getStatus());
            vo.setMsg(row.getMsg());
            vo.setCreateTime(row.getCreateTime());
            list.add(vo);
        }
        return Result.ok(PageResult.of(result.getTotal(), list, result.getCurrent(), result.getSize()));
    }
}
